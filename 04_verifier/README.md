# 验收器（verifier）

不依赖第三方库。做法：先 `go build ./cmd/server` 编出二进制，再用 `-addr 127.0.0.1:<空闲端口>` 起进程，
随后用标准库 `urllib` 逐条打 HTTP 用例，打印 `PASS/FAIL <用例名> | 细节`，末尾打 `SUMMARY passed=N failed=M`。

## 用法

```
python3 run_verifier.py --target ../03_reference --report /tmp/ref.md
python3 run_verifier.py --target ../02_starter
```

退出码：0 全过；1 有用例失败；2 构建失败。

## 设计要点

- 只经 HTTP 接口断言，不读服务内部状态，因此不同内部结构但行为等价的实现都能通过。
- 每条用例独立取名，失败时带细节（状态码 / 字段值），便于区分「功能没做」与「字段写错」。
- 覆盖：建单校验、分页与过滤、状态机（draft→sent→accepted）推进与终态保护、数量增减与不足拦截、统计口径、折扣迁移（discount_bp 整数分运算、discount_pct 旧字段兼容、互斥与越界拦截、向下取整）、汇总金额与明细一致。
