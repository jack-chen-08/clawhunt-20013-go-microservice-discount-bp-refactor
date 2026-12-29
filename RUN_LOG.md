# RUN_LOG — 20013 报价单微服务（重构迁移）

环境：`go version go1.27.5 linux/amd64`，`python3 --version` → Python 3.12.13，Ubuntu 22.04 x86_64；只用标准库。

- `01_starter` → rc=1 passed=30 failed=8
- `02_reference` → rc=0 passed=38 failed=0
- `03_alt_1` → rc=0 passed=38 failed=0
- `04_alt_2` → rc=0 passed=38 failed=0
- `05_bypass_1` → rc=1 passed=4 failed=34
- `06_m1_allow_both_discounts` → rc=1 passed=37 failed=1
- `07_m2_no_bp_upper_bound` → rc=1 passed=37 failed=1

## 1. starter（变更前）

starter 跑 verifier：30 passed, 8 failed（8 条新需求用例红，原有契约用例全绿）。

## 2. reference（参考解）

reference 跑 verifier：38 passed, 0 failed。

## 3. 等价实现 A / B（AC4）

alt_1 只改错误文案与启动日志、alt_2 把 JSON 响应改成整块 Marshal 写回，行为等价：

- alt_1：38 passed, 0 failed
- alt_2：38 passed, 0 failed

## 4. 规避假服务 bypass_1

只回空壳 200，不落任何业务规则：4 passed, 34 failed（≥1 红即判规避）。

## 5. 变异体（不完全实现）

- m1_allow_both_discounts：拿掉「`discount_pct` 与 `discount_bp` 不得同时给」的互斥校验（c33 应红） → 37 passed, 1 failed；红项 c33_both_discount_fields_rejected
- m2_no_bp_upper_bound：拿掉 `discount_bp` 上限 8000 的校验（c34 应红） → 37 passed, 1 failed；红项 c34_bp_out_of_range

## 6. 正文数字溯源

| 数字 | 出处 | 用例 |
|---|---|---|
| 38 条验收用例 | 04_verifier/checks.py 的 CHECKS 列表长度 | c01~c38 全量 |
| 3 条种子报价单 | data/seed.json（QT-0001~QT-0003） | c09_get_seed_record |
| 8 条迁移用例 | c31~c38（折扣迁移、互斥、越界、取整、汇总） | c31~c38 |
| 30 条原有契约用例 | c01~c30（建单、分页、状态机、统计） | c01~c30 |
| 1500 basis points | schema.go Validate 透传 discount_bp | c31_bp_discount_total |
| 8000 basis points 上限 | schema.go Validate 范围校验 | c34_bp_out_of_range |
| 34% 浮点陷阱 | 100 分 × 34% 旧浮点路径给 65、新整数分路径给 66 | c32_pct_backcompat_to_bp |
| 333 basis points 取整 | 999 × (10000-333) / 10000 向下取整 965 | c35_bp_floor_rounding |

## 7. 交付前复核修订（相对投标母版，2026-12-29）

复核时用实启服务手工打点，发现两处真问题并就地修掉（用例总数仍 38，矩阵数字不变）：

1. **数量操作后金额不重算**：`handleOps` 只改 `qty`、没回调 `Derive`，
   `POST /api/v1/quotes/{id}/ops {"kind":"add_item","quantity":2}` 后 `qty` 从 4 变 6
   而 `total_cents` 仍停在 8500（应为 12750）。`api.go` 在 starter 与 reference 同改：
   改完 `qty` 后补 `if s.cfg.Derive != nil { s.cfg.Derive(&s.cfg, rec) }`。
   断言同步加固：`c26_ops_add_qty` 追加 `total_cents == 20000`（8 × 2500），
   `c31_bp_discount_total` 追加 `add_item 1` 后 `qty == 5` 且 `total_cents == 10625`（5 × 2500 × 85%）。
2. **浮点陷阱示例不可复现**：Go 里 `float64(100) * (1 - 7/100.0)` 恰好是 `93.0`，
   旧口径并不产 92，原文「100 分 × 7% 算成 92 分」与本机实测矛盾。
   改为可复现示例：`100 分 × 34%`，旧口径 `int(65.99999999999999) = 65`，新整数分口径 `66`；
   `需求说明.md` / `docs/TASK.md` 同步改写，`c32_pct_backcompat_to_bp` 改为 `discount_pct=34`（期望 `bp=3400`、`total_cents=66`），
   starter 实测 c32 得 `total=65`，正好把旧口径的坑暴露在用例里。
