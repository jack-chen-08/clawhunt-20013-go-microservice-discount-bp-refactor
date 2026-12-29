# 报价单微服务（重构迁移：折扣百分比 → basis points）（参考解 reference）

单服务、零外部依赖（仅 Go 标准库）。台账存内存，启动时从 `data/seed.json` 载入 3 条报价单微服务（重构迁移：折扣百分比 → basis points）。

## 目录

```
.
├── cmd/server/main.go        进程入口（-addr / -config 两个 flag）
├── config/service.json       运行配置（监听地址、时区、日志目录、页面参数名…）
├── data/seed.json            种子数据 3 条（QT-0001 ~ QT-0003）
└── internal/api/
    ├── api.go                通用台账引擎（建单/查单/列表/操作/统计/健康检查）
    ├── loadcfg.go            配置装载（覆盖 Schema 缺省值）
    └── schema.go             本单业务配置（字段、状态机、折扣口径、统计）
```

## 运行

```
go build -o /tmp/svc ./cmd/server
/tmp/svc -addr 127.0.0.1:8080 -config config/service.json
curl -s http://127.0.0.1:8080/healthz
```
