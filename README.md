# 20013 · 报价单微服务（重构迁移·Go·专家）

交付包：**Go 1.22+ 单服务，只用标准库，无第三方依赖**；验收器为 Python 3 标准库脚本。

## 目录

```
01_requirement/需求说明.md      背景、变更要求、五列 AC 对照表
02_starter/                      初始 workspace（30 条原有契约用例通过，8 条新需求用例失败）
03_reference/                    参考解（38 条全过）
04_verifier/                     checks.py + run_verifier.py（只走 HTTP 断言）
05_license/                      授权与来源说明
docs/                            TASK.md / API.md / orders/20013.md
variants/ alt_1 alt_2 bypass_1   等价实现 A/B 与规避假服务
mutants/                         m1 m2 两个变异体
scripts/run_matrix.py            一键复跑矩阵
evidence/                        每个目标的完整 PASS/FAIL 输出
verification-artifacts/          matrix.json
RUN_LOG.md                       实跑记录与正文数字溯源
SHA256SUMS / ENVIRONMENT.md      校验和与复现环境
```

## 实跑矩阵（本机）

| 目标 | 结果 |
|---|---|
| `01_starter` | 30 passed, 8 failed |
| `02_reference` | 38 passed, 0 failed |
| `03_alt_1` | 38 passed, 0 failed |
| `04_alt_2` | 38 passed, 0 failed |
| `05_bypass_1` | 4 passed, 34 failed |
| `06_m1_allow_both_discounts` | 37 passed, 1 failed |
| `07_m2_no_bp_upper_bound` | 37 passed, 1 failed |

## 复跑

```
python3 scripts/run_matrix.py .
```
