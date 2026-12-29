# 接口契约（docs/API.md · 不可改）

改代码时可以新增字段，但下列路由路径、状态码语义、错误信封字段不得改。

## 1. 路由表

| # | 方法 | 路径 | 说明 |
|---|---|---|---|
| 1 | GET | `/healthz` | 健康检查，200 `{"status":"ok"}` |
| 2 | POST | `/api/v1/quotes` | 建单，201 返回整条记录 |
| 3 | GET | `/api/v1/quotes` | 列表，`?page=&page_size=&status=` 与字段过滤 |
| 4 | GET | `/api/v1/quotes/{id}` | 查单，不存在 404 `not_found` |
| 5 | POST | `/api/v1/quotes/{id}/ops` | 操作：`{"kind":"advance|add_item|remove_item","quantity":N}` |
| 6 | GET | `/api/v1/stats` | 统计：`total`、`by_status` 及本单自定义口径 |

## 2. 字段

`customer`, `product`, `qty`, `unit_price_cents`, `discount_pct`, `discount_bp`, `status`（`id`、`created_at` 由服务生成；必填项缺失 400 `missing_field`）

## 3. 状态机

draft → sent → accepted（终态再 advance → 422 `op_rejected`）

## 4. 错误信封（不得改结构）

```json
{"error": {"code": "invalid_field", "message": "……"}}
```

| code | HTTP | 场景 |
|---|---|---|
| `bad_json` | 400 | 请求体不是合法 JSON / 出现不认识的字段 |
| `missing_field` | 400 | 缺必填字段 |
| `bad_type` | 400 | 字段类型不符 |
| `invalid_field` | 400 | 字段取值不合法（业务校验） |
| `not_found` | 404 | 记录或路由不存在 |
| `unknown_kind` | 400 | 操作类型不支持 |
| `bad_quantity` | 400 | 操作数量非正整数 |
| `insufficient` | 422 | 数量不足 |

- 金额字段 `total_cents` 由 `Derive` 写入；`discount_pct` 与 `discount_bp` 互斥。
- `/api/v1/stats` 额外返回 `total_amount_cents` 与 `discounted_count`。
