package main

import (
	"flag"
	"log"
	"net/http"
	"os"
	"path/filepath"

	"quote-svc/internal/api"
)

type accessLog struct {
	next http.Handler
	f    *os.File
}

func (a accessLog) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	_, _ = a.f.WriteString(r.Method + " " + r.URL.RequestURI() + "\n")
	a.next.ServeHTTP(w, r)
}

func openAccessLog(dir string) (*os.File, error) {
	if dir == "" {
		return nil, nil
	}
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, err
	}
	return os.OpenFile(filepath.Join(dir, "access.log"), os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
}

func main() {
	addr := flag.String("addr", "", "监听地址覆盖")
	cfgPath := flag.String("config", "config/service.json", "服务配置路径")
	flag.Parse()

	cfg := api.LoadConfig(*cfgPath)
	if *addr != "" {
		cfg.Listen = *addr
	}
	if cfg.AddrEnv != "" {
		if v := os.Getenv(cfg.AddrEnv); v != "" {
			cfg.Listen = v
		}
	}
	h := http.Handler(nil)
	srv, err := api.NewServer(cfg)
	if err != nil {
		log.Fatalf("ERROR 启动失败：%v", err)
	}
	h = srv
	if f, err := openAccessLog(cfg.LogDir); err != nil {
		log.Printf("ERROR 日志目录不可写 %s：%v", cfg.LogDir, err)
	} else if f != nil {
		defer f.Close()
		h = accessLog{next: srv, f: f}
	}
	log.Printf("INFO 服务已启动 listen=%s health=%s tz=%s seed=%s", cfg.Listen, cfg.HealthPath, cfg.TZ.String(), cfg.SeedPath)
	if err := http.ListenAndServe(cfg.Listen, h); err != nil {
		log.Fatalf("ERROR 服务退出：%v", err)
	}
}
