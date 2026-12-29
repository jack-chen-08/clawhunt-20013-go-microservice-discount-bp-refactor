# 报价单微服务（重构迁移：折扣百分比 → basis points）（初始 workspace starter）

变更前的服务：只有 `discount_pct` 百分比折扣、浮点计算金额，`discount_bp` 与金额统计口径尚未落地。

## 目录

```
.
├── cmd/server/main.go
├── config/service.json
├── data/seed.json            种子数据 3 条（QT-0001 ~ QT-0003）
└── internal/api/
    ├── api.go                通用台账引擎
    ├── loadcfg.go            配置装载
    └── schema.go             本单业务配置（变更前）
```

## 运行

```
go build -o /tmp/svc ./cmd/server
/tmp/svc -addr 127.0.0.1:8080 -config config/service.json
curl -s http://127.0.0.1:8080/healthz
```
