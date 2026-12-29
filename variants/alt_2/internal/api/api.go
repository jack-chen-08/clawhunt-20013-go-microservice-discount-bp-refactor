package api

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Field 描述一条业务字段：JSON 字段名、类型、是否必填、缺省值。
type Field struct {
	Name     string
	Type     string // string | int | float | bool
	Required bool
	Default  any
}

// Config 是引擎的运行配置：不同题目只换 Config 与钩子，引擎本身不动。
type Config struct {
	Resource      string // 资源名，路由前缀 /api/v1/<Resource>
	IDPrefix      string
	Fields        []Field
	StatusField   string
	QtyField      string
	OpKinds       map[string]int // 操作类型 → 数量增量符号：1 增 / -1 减 / 0 交给 OpHook
	OpHook        func(cfg *Config, rec map[string]any, quantity int) (int, error)
	StatusFn      func(cfg *Config, rec map[string]any)
	Derive        func(cfg *Config, rec map[string]any)
	Validate      func(cfg *Config, rec map[string]any) error
	Stats         func(cfg *Config, recs []map[string]any) map[string]any
	HealthPath    string
	Listen        string
	SeedPath      string
	LogDir        string
	TZ            *time.Location
	TimeFormat    string // rfc3339 | rfc3339utc | plain
	PageParam     string
	PageSizeParam string
	PlainErrors   bool
	RequireSign   bool
	SignHeader    string
	SignValue     string
	CreateStatus  int
	AllowUnknown  bool
	BoundaryInclusive bool
	AddrEnv       string
	Filters       []string // 允许作为列表过滤条件的字段名
}

// Server 是带锁的内存台账服务。
type Server struct {
	mu   sync.RWMutex
	cfg  Config
	recs map[string]map[string]any
	seq  int
}

func NewServer(cfg Config) (*Server, error) {
	if cfg.PageParam == "" {
		cfg.PageParam = "page"
	}
	if cfg.PageSizeParam == "" {
		cfg.PageSizeParam = "page_size"
	}
	if cfg.HealthPath == "" {
		cfg.HealthPath = "/healthz"
	}
	if cfg.CreateStatus == 0 {
		cfg.CreateStatus = http.StatusCreated
	}
	if cfg.TZ == nil {
		cfg.TZ = time.UTC
	}
	if cfg.TimeFormat == "" {
		cfg.TimeFormat = "rfc3339"
	}
	s := &Server{cfg: cfg, recs: map[string]map[string]any{}}
	raw, err := os.ReadFile(cfg.SeedPath)
	if err != nil {
		return nil, err
	}
	var seed []map[string]any
	if err := json.Unmarshal(raw, &seed); err != nil {
		return nil, err
	}
	for _, rec := range seed {
		id := asStr(rec["id"])
		if id == "" {
			continue
		}
		s.recs[id] = rec
		s.seq++
	}
	return s, nil
}

// ── 取值助手 ────────────────────────────────────────────────────────────────
func asFloat(v any) float64 {
	switch t := v.(type) {
	case float64:
		return t
	case int:
		return float64(t)
	case int64:
		return float64(t)
	case string:
		f, _ := strconv.ParseFloat(t, 64)
		return f
	}
	return 0
}

func asInt(v any) int { return int(asFloat(v)) }

func asStr(v any) string {
	if rs, ok := v.(string); ok {
		return rs
	}
	return ""
}

func asBool(v any) bool {
	if b, ok := v.(bool); ok {
		return b
	}
	return false
}

func (s *Server) json(w http.ResponseWriter, code int, payload any) {
	raw, err := json.Marshal(payload)
	if err != nil {
		http.Error(w, "marshal failed", http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	_, _ = w.Write(append(raw, '\n'))
}

func (s *Server) err(w http.ResponseWriter, status int, code, msg string) {
	if s.cfg.PlainErrors {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		w.WriteHeader(status)
		_, _ = w.Write([]byte(msg))
		return
	}
	s.json(w, status, map[string]any{"error": map[string]any{"code": code, "message": msg}})
}

func (s *Server) now() string {
	switch s.cfg.TimeFormat {
	case "plain":
		return time.Now().In(s.cfg.TZ).Format("2006-01-02 15:04:05")
	case "rfc3339utc":
		return time.Now().UTC().Format(time.RFC3339)
	default:
		return time.Now().In(s.cfg.TZ).Format(time.RFC3339)
	}
}

// ── 路由 ────────────────────────────────────────────────────────────────────
func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	path := strings.Trim(r.URL.Path, "/")

	if r.Method == http.MethodGet && path == strings.Trim(s.cfg.HealthPath, "/") {
		s.json(w, http.StatusOK, map[string]any{"status": "ok"})
		return
	}
	if r.Method == http.MethodGet && path == "api/v1/stats" {
		s.handleStats(w, r)
		return
	}
	if r.Method == http.MethodPost && s.cfg.RequireSign {
		if r.Header.Get(s.cfg.SignHeader) != s.cfg.SignValue {
			s.err(w, http.StatusUnauthorized, "unauthorized", "签名校验失败")
			return
		}
	}
	base := "api/v1/" + s.cfg.Resource
	switch {
	case path == base && r.Method == http.MethodPost:
		s.handleCreate(w, r)
		return
	case path == base && r.Method == http.MethodGet:
		s.handleList(w, r)
		return
	case strings.HasPrefix(path, base+"/"):
		rest := strings.TrimPrefix(path, base+"/")
		if r.Method == http.MethodPost && strings.HasSuffix(rest, "/ops") {
			s.handleOps(w, r, strings.TrimSuffix(rest, "/ops"))
			return
		}
		if r.Method == http.MethodGet && rest != "" && !strings.Contains(rest, "/") {
			s.handleGet(w, r, rest)
			return
		}
	}
	s.err(w, http.StatusNotFound, "not_found", "路由不存在")
}

// ── 建单 ────────────────────────────────────────────────────────────────────
func (s *Server) handleCreate(w http.ResponseWriter, r *http.Request) {
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20))
	if !s.cfg.AllowUnknown {
		dec.DisallowUnknownFields()
	}
	var body map[string]any
	if err := dec.Decode(&body); err != nil {
		s.err(w, http.StatusBadRequest, "bad_json", "请求体不是合法 JSON："+err.Error())
		return
	}
	if !s.cfg.AllowUnknown {
		allowed := map[string]bool{}
		for _, f := range s.cfg.Fields {
			allowed[f.Name] = true
		}
		for k := range body {
			if !allowed[k] {
				s.err(w, http.StatusBadRequest, "bad_json", "不认识的字段 "+k)
				return
			}
		}
	}
	rec := map[string]any{}
	for _, f := range s.cfg.Fields {
		v, ok := body[f.Name]
		if !ok || v == nil {
			if f.Required {
				s.err(w, http.StatusBadRequest, "missing_field", "缺必填字段 "+f.Name)
				return
			}
			if f.Default != nil {
				rec[f.Name] = f.Default
			}
			continue
		}
		switch f.Type {
		case "int":
			if _, isNum := v.(float64); !isNum {
				s.err(w, http.StatusBadRequest, "bad_type", f.Name+" 须为整数")
				return
			}
			rec[f.Name] = int(asFloat(v))
		case "float":
			if _, isNum := v.(float64); !isNum {
				s.err(w, http.StatusBadRequest, "bad_type", f.Name+" 须为数值")
				return
			}
			rec[f.Name] = asFloat(v)
		case "bool":
			if _, isBool := v.(bool); !isBool {
				s.err(w, http.StatusBadRequest, "bad_type", f.Name+" 须为布尔")
				return
			}
			rec[f.Name] = asBool(v)
		default:
			if _, isStr := v.(string); !isStr {
				s.err(w, http.StatusBadRequest, "bad_type", f.Name+" 须为字符串")
				return
			}
			rec[f.Name] = asStr(v)
		}
	}
	if s.cfg.Validate != nil {
		if err := s.cfg.Validate(&s.cfg, rec); err != nil {
			s.err(w, http.StatusBadRequest, "invalid_field", err.Error())
			return
		}
	}
	s.mu.Lock()
	s.seq++
	id := fmt.Sprintf("%s-%04d", s.cfg.IDPrefix, s.seq)
	rec["id"] = id
	rec["created_at"] = s.now()
	if s.cfg.Derive != nil {
		s.cfg.Derive(&s.cfg, rec)
	}
	if s.cfg.StatusField != "" && s.cfg.StatusFn != nil {
		s.cfg.StatusFn(&s.cfg, rec)
	}
	s.recs[id] = rec
	s.mu.Unlock()
	s.json(w, s.cfg.CreateStatus, rec)
}

// ── 查单 ────────────────────────────────────────────────────────────────────
func (s *Server) handleGet(w http.ResponseWriter, _ *http.Request, id string) {
	s.mu.RLock()
	rec, ok := s.recs[id]
	s.mu.RUnlock()
	if !ok {
		s.err(w, http.StatusNotFound, "not_found", "记录不存在 "+id)
		return
	}
	s.json(w, http.StatusOK, rec)
}

// ── 列表 ────────────────────────────────────────────────────────────────────
func (s *Server) handleList(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	statusWant := q.Get("status")
	page := 1
	if v, err := strconv.Atoi(q.Get(s.cfg.PageParam)); err == nil && v > 0 {
		page = v
	}
	size := 20
	if v, err := strconv.Atoi(q.Get(s.cfg.PageSizeParam)); err == nil && v > 0 {
		size = v
	}
	filters := [][2]string{}
	for _, name := range s.cfg.Filters {
		if v := q.Get(name); v != "" {
			filters = append(filters, [2]string{name, v})
		}
	}
	s.mu.RLock()
	items := make([]map[string]any, 0, len(s.recs))
	for _, rec := range s.recs {
		if statusWant != "" && s.cfg.StatusField != "" && asStr(rec[s.cfg.StatusField]) != statusWant {
			continue
		}
		skip := false
		for _, kv := range filters {
			got := rec[kv[0]]
			if b, isBool := got.(bool); isBool {
				if (kv[1] == "true") != b {
					skip = true
				}
				continue
			}
			if asStr(got) != kv[1] {
				skip = true
			}
		}
		if skip {
			continue
		}
		items = append(items, rec)
	}
	s.mu.RUnlock()
	sortRecs(items)
	total := len(items)
	start := (page - 1) * size
	if start > total {
		start = total
	}
	end := start + size
	if end > total {
		end = total
	}
	page_items := items[start:end]
	psOut := size
	s.json(w, http.StatusOK, map[string]any{
		"items":     page_items,
		"total":     total,
		"page":      page,
		"page_size": psOut,
	})
}

func sortRecs(items []map[string]any) {
	for i := 1; i < len(items); i++ {
		for j := i; j > 0 && asStr(items[j]["id"]) < asStr(items[j-1]["id"]); j-- {
			items[j], items[j-1] = items[j-1], items[j]
		}
	}
}

// ── 操作 ────────────────────────────────────────────────────────────────────
func (s *Server) handleOps(w http.ResponseWriter, r *http.Request, id string) {
	var body struct {
		Kind     string  `json:"kind"`
		Quantity float64 `json:"quantity"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20)).Decode(&body); err != nil {
		s.err(w, http.StatusBadRequest, "bad_json", "请求体不是合法 JSON")
		return
	}
	if body.Kind == "" {
		s.err(w, http.StatusBadRequest, "missing_field", "缺 kind")
		return
	}
	delta, known := s.cfg.OpKinds[body.Kind]
	if !known {
		s.err(w, http.StatusBadRequest, "unknown_kind", "不支持的操作类型 "+body.Kind)
		return
	}
	qty := int(body.Quantity)
	if delta != 0 && qty <= 0 {
		s.err(w, http.StatusBadRequest, "bad_quantity", "quantity 须为正整数")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	rec, ok := s.recs[id]
	if !ok {
		s.err(w, http.StatusNotFound, "not_found", "记录不存在 "+id)
		return
	}
	cur := asInt(rec[s.cfg.QtyField])
	var next int
	switch {
	case delta > 0:
		next = cur + qty
	case delta < 0:
		if cur-qty < 0 {
			s.err(w, http.StatusUnprocessableEntity, "insufficient", "数量不足，当前 "+strconv.Itoa(cur))
			return
		}
		next = cur - qty
	default:
		if s.cfg.OpHook == nil {
			s.err(w, http.StatusBadRequest, "unknown_kind", "不支持的操作类型 "+body.Kind)
			return
		}
		v, err := s.cfg.OpHook(&s.cfg, rec, qty)
		if err != nil {
			s.err(w, http.StatusUnprocessableEntity, "op_rejected", err.Error())
			return
		}
		next = v
	}
	rec[s.cfg.QtyField] = next
	if s.cfg.Derive != nil {
		s.cfg.Derive(&s.cfg, rec)
	}
	if s.cfg.StatusFn != nil {
		s.cfg.StatusFn(&s.cfg, rec)
	}
	s.json(w, http.StatusOK, rec)
}

// ── 统计 ────────────────────────────────────────────────────────────────────
func (s *Server) handleStats(w http.ResponseWriter, _ *http.Request) {
	s.mu.RLock()
	by := map[string]int{}
	recs := make([]map[string]any, 0, len(s.recs))
	for _, rec := range s.recs {
		recs = append(recs, rec)
		if s.cfg.StatusField != "" {
			by[asStr(rec[s.cfg.StatusField])]++
		}
	}
	s.mu.RUnlock()
	out := map[string]any{"total": len(recs), "by_status": by}
	if s.cfg.Stats != nil {
		for k, v := range s.cfg.Stats(&s.cfg, recs) {
			out[k] = v
		}
	}
	s.json(w, http.StatusOK, out)
}
