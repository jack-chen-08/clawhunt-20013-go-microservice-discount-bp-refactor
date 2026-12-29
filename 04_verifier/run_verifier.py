#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用验收框架：构建并启动 Go 服务，逐条跑 checks，打印 PASS/FAIL 与汇总。

用法: python3 run_verifier.py --target <服务目录> [--port N] [--report file.md]
退出码: 0 全过；1 有失败；2 构建或启动失败。
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Client:
    def __init__(self, base):
        self.base = base

    def req(self, method, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        r = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            r.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            r.add_header(k, v)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                raw = resp.read().decode("utf-8", "replace")
                ct = resp.headers.get("Content-Type", "")
                return resp.status, raw, ct
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace"), e.headers.get("Content-Type", "")

    def j(self, method, path, body=None, headers=None):
        st, raw, ct = self.req(method, path, body, headers)
        try:
            return st, json.loads(raw), ct
        except Exception:
            return st, {"_raw": raw[:200]}, ct


def build(target, out):
    go = os.path.expanduser("~/sdk/go/bin/go")
    if not os.path.exists(go):
        go = "go"
    env = dict(os.environ, GOCACHE=os.path.expanduser("~/.cache/go-build"), GOFLAGS="-mod=mod", GOPATH=os.path.expanduser("~/go"))
    r = subprocess.run([go, "build", "-o", out, "./cmd/server"], cwd=target, env=env,
                       capture_output=True, text=True, timeout=300)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def wait_ready(base, path="/healthz", timeout=8.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(base + path, timeout=1) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--report", default="")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    target = os.path.abspath(os.path.expanduser(args.target))
    tmp = tempfile.mkdtemp(prefix="verify_")
    binary = os.path.join(tmp, "svc")
    rc, log = build(target, binary)
    if rc != 0:
        print("BUILD_FAIL " + log[-800:])
        return 2
    port = free_port()
    addr = f"127.0.0.1:{port}"
    proc = subprocess.Popen([binary, "-addr", addr, "-config", "config/service.json"], cwd=target,
                            stdout=open(os.path.join(tmp, "svc.log"), "w"),
                            stderr=subprocess.STDOUT)
    try:
        base = f"http://{addr}"
        ok = wait_ready(base)
        c = Client(base)
        import checks
        results = []
        for name, fn in checks.CHECKS:
            try:
                good, detail = fn(c, target)
            except Exception as e:  # noqa: BLE001
                good, detail = False, f"异常 {type(e).__name__}: {e}"
            results.append((name, bool(good), str(detail)))
            print(("PASS " if good else "FAIL ") + name + " | " + str(detail))
        passed = sum(1 for _, g, _ in results if g)
        failed = len(results) - passed
        print(f"\nSUMMARY health_ready={ok} passed={passed} failed={failed}")
        if args.report:
            with open(args.report, "w", encoding="utf-8") as f:
                f.write(f"| 用例 | 结果 | 细节 |\n|---|---|---|\n")
                for n, g, d in results:
                    f.write(f"| {n} | {'PASS' if g else 'FAIL'} | {d.replace('|', '/')} |\n")
                f.write(f"\npassed={passed} failed={failed}\n")
        return 0 if failed == 0 else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
