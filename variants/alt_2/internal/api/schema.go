package api

import (
	"errors"
	"time"
)

var advanceMap = map[string]string{
	"draft": "sent",
	"sent":  "accepted",
}

// totalCents 迁移后的金额口径：整数分运算，qty * unit_price_cents * (10000 - bp) / 10000 向下取整。
func totalCents(rec map[string]any) int {
	raw := asInt(rec["qty"]) * asInt(rec["unit_price_cents"])
	bp := asInt(rec["discount_bp"])
	return raw * (10000 - bp) / 10000
}

// Schema 返回本单业务配置：报价单字段、状态机、折扣迁移口径、统计。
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
			{Name: "discount_pct", Type: "int"},
			{Name: "discount_bp", Type: "int"},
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
			_, hasPct := rec["discount_pct"]
			_, hasBp := rec["discount_bp"]
			if hasPct && hasBp {
				return errors.New("discount_pct 与 discount_bp 不得同时给")
			}
			switch {
			case hasBp:
				if asInt(rec["discount_bp"]) < 0 || asInt(rec["discount_bp"]) > 8000 {
					return errors.New("discount_bp 须在 0..8000 之间")
				}
				rec["discount_pct"] = asInt(rec["discount_bp"]) / 100
			case hasPct:
				if asInt(rec["discount_pct"]) < 0 || asInt(rec["discount_pct"]) > 80 {
					return errors.New("discount_pct 须在 0..80 之间")
				}
				rec["discount_bp"] = asInt(rec["discount_pct"]) * 100
			default:
				rec["discount_pct"] = 0
				rec["discount_bp"] = 0
			}
			if asInt(rec["qty"]) <= 0 {
				return errors.New("qty 须为正整数")
			}
			if asInt(rec["unit_price_cents"]) <= 0 {
				return errors.New("unit_price_cents 须为正整数")
			}
			return nil
		},
		Stats: func(cfg *Config, recs []map[string]any) map[string]any {
			total := 0
			disc := 0
			for _, r := range recs {
				total += asInt(r["total_cents"])
				if asInt(r["discount_bp"]) > 0 {
					disc++
				}
			}
			return map[string]any{"total_amount_cents": total, "discounted_count": disc}
		},
		Filters:    []string{"status", "customer"},
		HealthPath: "/healthz",
		Listen:     "127.0.0.1:8080",
		SeedPath:   "data/seed.json",
		LogDir:     "logs",
		TimeFormat: "rfc3339",
	}
}
