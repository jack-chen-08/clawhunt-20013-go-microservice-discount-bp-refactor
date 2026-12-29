# ENVIRONMENT —— 20013 复现环境

## 版本（实测）

| 组件 | 版本 | 命令 |
|---|---|---|
| OS | Ubuntu 22.04 (WSL2) x86_64 | `uname -a` |
| Go | go1.27.5 linux/amd64（要求 ≥1.22） | `go version` |
| Python | 3.12.13（要求 ≥3.8） | `python3 --version` |

## 依赖

无第三方依赖：Go 只用标准库（`net/http`、`encoding/json`、`os`、`time`、`strconv`、`sync`），
verifier 只用 `urllib`、`json`、`subprocess`、`socket`、`tempfile`。

## 启动与自测

```
cd 03_reference && go build -o /tmp/svc ./cmd/server && /tmp/svc -addr 127.0.0.1:8080 -config config/service.json
python3 04_verifier/run_verifier.py --target 03_reference
```

## 端口

verifier 自行选空闲端口并以 `-addr 127.0.0.1:<port>` 启动被测服务，不占用固定端口。
