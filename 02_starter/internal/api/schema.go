package api

import (
	"errors"
	"time"
)

var advanceMap = map[string]string{
	"draft": "sent",
	"sent":  "accepted",
}

// totalCents 迁移前的金额口径：百分比折扣走浮点运算后截断为整数分。
func totalCents(rec map[string]any) int {
	raw := float64(asInt(rec["qty"]) * asInt(rec["unit_price_cents"]))
	pct := float64(asInt(rec["discount_pct"]))
	return int(raw * (1 - pct/100.0))
}

// Schema 返回本单业务配置：报价单字段、状态机、折扣口径。
func Schema() Config {
	return Config{
		Resource:    "quotes",
		IDPrefix:    "QT",
		StatusField: "status",
		QtyField:    "qty",
		TZ:          time.FixedZone("CST", 8*3600),
		Fields: []Field{
			{Name: "customer", Type: "string", Required: true},
			{Name: "product", Type: "string", Required: true},
			{Name: "qty", Type: "int", Required: true},
			{Name: "unit_price_cents", Type: "int", Required: true},
			{Name: "discount_pct", Type: "int", Default: 0},
			{Name: "status", Type: "string", Default: "draft"},
		},
		OpKinds: map[string]int{"advance": 0, "add_item": 1, "remove_item": -1},
		OpHook: func(cfg *Config, rec map[string]any, _ int) (int, error) {
			cur := asStr(rec["status"])
			next, ok := advanceMap[cur]
			if !ok {
				return asInt(rec[cfg.QtyField]), errors.New("状态 " + cur + " 已是终态，不能再推进")
			}
			rec["status"] = next
			return asInt(rec[cfg.QtyField]), nil
		},
		Derive: func(cfg *Config, rec map[string]any) {
			rec["total_cents"] = totalCents(rec)
		},
		Validate: func(cfg *Config, rec map[string]any) error {
			if asInt(rec["discount_pct"]) < 0 || asInt(rec["discount_pct"]) > 80 {
				return errors.New("discount_pct 须在 0..80 之间")
			}
			if asInt(rec["qty"]) <= 0 {
				return errors.New("qty 须为正整数")
			}
			if asInt(rec["unit_price_cents"]) <= 0 {
				return errors.New("unit_price_cents 须为正整数")
			}
			return nil
		},
		Filters:    []string{"status", "customer"},
		HealthPath: "/healthz",
		Listen:     "127.0.0.1:8080",
		SeedPath:   "data/seed.json",
		LogDir:     "logs",
		TimeFormat: "rfc3339",
	}
}
