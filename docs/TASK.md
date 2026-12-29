# 任务说明：报价单微服务 —— 折扣口径重构迁移（百分比 → basis points）

## 你是谁

你是「城北五金」的外包后端工程师。报价单服务 `02_starter/` 已在用，只支持整数百分比折扣
`discount_pct`，金额走浮点计算。财务发现 `100 分 × 34%` 算成 65 分（应为 66 分），
且新渠道要按 basis points 下发折扣。你要在不破坏既有接口的前提下完成这次迁移。

## 你要做什么

在 `02_starter/` 基础上改代码，令 `04_verifier/` 的 38 条验收用例全过（目标 `38 passed, 0 failed`）：

- 变更前代码的既有行为（建单、分页、过滤、状态机、数量操作、统计 by_status）必须保持。
- 新增 `discount_bp`，金额改为整数分运算并向下取整；`discount_pct` 向后兼容换算。
- 两字段同给或 `discount_bp` 越界要 400 `invalid_field`。
- `/api/v1/stats` 增加 `total_amount_cents` 与 `discounted_count`。

## 运行与自测

```
cd 02_starter
go build -o /tmp/svc ./cmd/server
/tmp/svc -addr 127.0.0.1:8080 -config config/service.json
python3 ../04_verifier/run_verifier.py --target ../02_starter
```

## 约束

- 只用 Go 标准库，不引第三方依赖，不改路由与错误信封字段（见 `docs/API.md`）。
- 状态机仍是 `draft → sent → accepted`，终态 `accepted` 再 advance 返回 422 `op_rejected`。
- 参考解见 `03_reference/`（做完再看）。
