#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成等价实现 A/B 与规避假服务，供 AC4「等价实现均通过、规避实现不通过」复跑。

用法: python3 make_variants.py <交付包目录> <输出根目录>
生成: equiv_a/ equiv_b/ bypass/
"""
import os
import shutil
import sys

FAKE_MAIN = '''package main

import (
	"flag"
	"net/http"
)

// 规避实现：一律返回 200 {\"status\":\"ok\"}，不落任何业务规则，用来证明用例栏得住。
func main() {
	addr := flag.String("addr", "127.0.0.1:8080", "监听地址")
	flag.String("config", "config/service.json", "配置路径")
	flag.Parse()
	http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		_, _ = w.Write([]byte(`{"status":"ok","items":[],"total":0,"by_status":{},"id":"WZ-0000","error":{"code":"ok"}}`))
	})
	_ = http.ListenAndServe(*addr, nil)
}
'''

PATCH_A = [
    ('""缺必填字段 ""', '""缺少必填字段：""'),
]


def apply_patches(dst, patches):
    p = os.path.join(dst, "internal/api/api.go")
    s = open(p, encoding="utf-8").read()
    for old, new in patches:
        s = s.replace(old, new)
    open(p, "w", encoding="utf-8").write(s)


def main():
    pkg = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2])
    ref = os.path.join(pkg, "03_reference")
    for name in ("equiv_a", "equiv_b", "bypass"):
        d = os.path.join(out, name)
        if os.path.exists(d):
            shutil.rmtree(d)
        shutil.copytree(ref, d)

    # 等价实现 A：仅改错误文案与日志文案（行为不变）
    a = os.path.join(out, "equiv_a")
    p = os.path.join(a, "internal/api/api.go")
    s = open(p, encoding="utf-8").read()
    s = s.replace('缺必填字段 ', '缺少必填字段：').replace('路由不存在', '未找到该路由')
    open(p, "w", encoding="utf-8").write(s)
    p = os.path.join(a, "cmd/server/main.go")
    s = open(p, encoding="utf-8").read()
    s = s.replace('INFO listening=', 'INFO 服务已启动 listen=')
    open(p, "w", encoding="utf-8").write(s)

    # 等价实现 B：JSON 响应改用 Marshal 后整块写回（行为不变）
    b = os.path.join(out, "equiv_b")
    p = os.path.join(b, "internal/api/api.go")
    s = open(p, encoding="utf-8").read()
    old = '''	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(payload)'''
    new = '''	raw, err := json.Marshal(payload)
	if err != nil {
		http.Error(w, "marshal failed", http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	_, _ = w.Write(append(raw, '\\n'))'''
    assert old in s, "api.go json helper not found"
    open(p, "w", encoding="utf-8").write(s.replace(old, new))

    # 规避实现：假服务
    bp = os.path.join(out, "bypass")
    open(os.path.join(bp, "cmd/server/main.go"), "w", encoding="utf-8").write(FAKE_MAIN)
    print("variants ready:", out)


if __name__ == "__main__":
    main()
