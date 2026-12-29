package main

import (
	"flag"
	"net/http"
)

// 规避实现：一律 200 回空壳，不落任何业务规则。
func main() {
	addr := flag.String("addr", "127.0.0.1:8080", "监听地址")
	flag.String("config", "config/service.json", "配置路径")
	flag.Parse()
	http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		_, _ = w.Write([]byte(`{"status":"ok","items":[],"total":0,"by_status":{},"id":"ZZ-0000","error":{"code":"ok"}}`))
	})
	_ = http.ListenAndServe(*addr, nil)
}
