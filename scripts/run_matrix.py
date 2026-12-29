#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反规避 / 等价实现矩阵：把 等价A、等价B、规避假服务、变异 m1/m2 全跑一遍。

用法: python3 scripts/run_matrix.py <交付包目录>
产出: variants/alt_1 alt_2 bypass_1、mutants/m1_* m2_*、evidence/*.txt、verification-artifacts/matrix.json
"""
import json
import os
import shutil
import subprocess
import sys

FAKE_MAIN = '''package main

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
'''


def copy_ref(ref, dst):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(ref, dst, ignore=shutil.ignore_patterns("logs", "__pycache__"))


def make_equiv_a(ref, dst):
    copy_ref(ref, dst)
    p = os.path.join(dst, "internal/api/api.go")
    s = open(p, encoding="utf-8").read()
    s = s.replace("缺必填字段 ", "缺少必填字段：").replace("路由不存在", "未找到该路由")
    open(p, "w", encoding="utf-8").write(s)
    p = os.path.join(dst, "cmd/server/main.go")
    s = open(p, encoding="utf-8").read()
    s = s.replace("INFO listening=", "INFO 服务已启动 listen=")
    open(p, "w", encoding="utf-8").write(s)


def make_equiv_b(ref, dst):
    copy_ref(ref, dst)
    p = os.path.join(dst, "internal/api/api.go")
    s = open(p, encoding="utf-8").read()
    old = '''\tw.Header().Set("Content-Type", "application/json; charset=utf-8")
\tw.WriteHeader(code)
\t_ = json.NewEncoder(w).Encode(payload)'''
    new = '''\traw, err := json.Marshal(payload)
\tif err != nil {
\t\thttp.Error(w, "marshal failed", http.StatusInternalServerError)
\t\treturn
\t}
\tw.Header().Set("Content-Type", "application/json; charset=utf-8")
\tw.WriteHeader(code)
\t_, _ = w.Write(append(raw, '\\n'))'''
    assert old in s, "api.go json helper not found"
    open(p, "w", encoding="utf-8").write(s.replace(old, new))


def make_bypass(ref, dst):
    copy_ref(ref, dst)
    open(os.path.join(dst, "cmd/server/main.go"), "w", encoding="utf-8").write(FAKE_MAIN)


def apply_mutant(ref, dst, spec):
    copy_ref(ref, dst)
    for target, old, new in spec["patches"]:
        p = os.path.join(dst, target)
        s = open(p, encoding="utf-8").read()
        assert old in s, f"mutant patch 未命中 {spec['name']}: {target}"
        open(p, "w", encoding="utf-8").write(s.replace(old, new))


def run_verifier(pkg, target):
    cmd = [sys.executable, os.path.join(pkg, "04_verifier", "run_verifier.py"), "--target", target]
    r = subprocess.run(cmd, cwd=os.path.join(pkg, "04_verifier"), capture_output=True, text=True, timeout=900)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def parse(text):
    p = f = 0
    for ln in text.splitlines():
        if ln.startswith("SUMMARY "):
            for tok in ln.split():
                if tok.startswith("passed="):
                    p = int(tok.split("=")[1])
                if tok.startswith("failed="):
                    f = int(tok.split("=")[1])
    return p, f


def main():
    pkg = os.path.abspath(sys.argv[1])
    spec = json.load(open(os.path.join(pkg, "scripts", "mutants.json"), encoding="utf-8"))
    ref = os.path.join(pkg, "03_reference")
    evi = os.path.join(pkg, "evidence")
    os.makedirs(evi, exist_ok=True)
    os.makedirs(os.path.join(pkg, "verification-artifacts"), exist_ok=True)

    make_equiv_a(ref, os.path.join(pkg, "variants", "alt_1"))
    make_equiv_b(ref, os.path.join(pkg, "variants", "alt_2"))
    make_bypass(ref, os.path.join(pkg, "variants", "bypass_1"))
    for m in spec["mutants"]:
        apply_mutant(ref, os.path.join(pkg, "mutants", m["name"]), m)

    targets = [
        ("01_starter", os.path.join(pkg, "02_starter")),
        ("02_reference", ref),
        ("03_alt_1", os.path.join(pkg, "variants", "alt_1")),
        ("04_alt_2", os.path.join(pkg, "variants", "alt_2")),
        ("05_bypass_1", os.path.join(pkg, "variants", "bypass_1")),
    ] + [("0%d_%s" % (6 + i, m["name"]), os.path.join(pkg, "mutants", m["name"])) for i, m in enumerate(spec["mutants"])]

    rows = []
    for tag, path in targets:
        rc, out = run_verifier(pkg, path)
        p, f = parse(out)
        open(os.path.join(evi, tag + ".txt"), "w", encoding="utf-8").write(out)
        rows.append({"target": tag, "rc": rc, "passed": p, "failed": f})
        print("%-28s rc=%d passed=%d failed=%d" % (tag, rc, p, f))
    json.dump({"package": os.path.basename(os.path.dirname(pkg)), "rows": rows},
              open(os.path.join(pkg, "verification-artifacts", "matrix.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
