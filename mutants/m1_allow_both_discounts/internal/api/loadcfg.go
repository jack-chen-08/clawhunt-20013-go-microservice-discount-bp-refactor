package api

import (
	"encoding/json"
	"log"
	"os"
	"time"
)

type fileConfig struct {
	Listen            string `json:"listen"`
	HealthPath        string `json:"health_path"`
	LogDir            string `json:"log_dir"`
	TZ                string `json:"tz"`
	SeedPath          string `json:"seed_path"`
	TimeFormat        string `json:"time_format"`
	PageParam         string `json:"page_param"`
	PageSizeParam     string `json:"page_size_param"`
	PlainErrors       *bool  `json:"plain_errors"`
	RequireSign       *bool  `json:"require_sign"`
	SignHeader        string `json:"sign_header"`
	SignValue         string `json:"sign_value"`
	CreateStatus      int    `json:"create_status"`
	BoundaryInclusive *bool  `json:"boundary_inclusive"`
	AddrEnv           string `json:"addr_env"`
}

// LoadConfig 读 config/service.json，覆盖 Schema() 里的缺省值。
func LoadConfig(path string) Config {
	cfg := Schema()
	raw, err := os.ReadFile(path)
	if err != nil {
		log.Printf("WARN 读不到配置 %s：%v", path, err)
		return cfg
	}
	var fc fileConfig
	if err := json.Unmarshal(raw, &fc); err != nil {
		log.Printf("WARN 配置解析失败：%v", err)
		return cfg
	}
	if fc.Listen != "" {
		cfg.Listen = fc.Listen
	}
	if fc.HealthPath != "" {
		cfg.HealthPath = fc.HealthPath
	}
	if fc.LogDir != "" {
		cfg.LogDir = fc.LogDir
	}
	if fc.TZ != "" {
		if loc, e := time.LoadLocation(fc.TZ); e == nil {
			cfg.TZ = loc
		} else {
			log.Printf("WARN 时区 %q 加载失败：%v", fc.TZ, e)
		}
	}
	if fc.SeedPath != "" {
		cfg.SeedPath = fc.SeedPath
	}
	if fc.TimeFormat != "" {
		cfg.TimeFormat = fc.TimeFormat
	}
	if fc.PageParam != "" {
		cfg.PageParam = fc.PageParam
	}
	if fc.PageSizeParam != "" {
		cfg.PageSizeParam = fc.PageSizeParam
	}
	if fc.PlainErrors != nil {
		cfg.PlainErrors = *fc.PlainErrors
	}
	if fc.RequireSign != nil {
		cfg.RequireSign = *fc.RequireSign
	}
	if fc.SignHeader != "" {
		cfg.SignHeader = fc.SignHeader
	}
	if fc.SignValue != "" {
		cfg.SignValue = fc.SignValue
	}
	if fc.CreateStatus != 0 {
		cfg.CreateStatus = fc.CreateStatus
	}
	if fc.BoundaryInclusive != nil {
		cfg.BoundaryInclusive = *fc.BoundaryInclusive
	}
	if fc.AddrEnv != "" {
		cfg.AddrEnv = fc.AddrEnv
	}
	return cfg
}
