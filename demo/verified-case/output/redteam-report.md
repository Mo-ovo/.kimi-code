# RedTeam DD Vertical Slice Report

- Run ID: `VERIFIED-RUN-001`
- Candidate ID: `VERIFIED-CANDIDATE-001`
- Finding ID: `F-GM-NUMERIC-CONFLICT-001`
- Business status: **CONTRADICTION**
- Independent review: **ACCEPT**

## Finding

外部材料称2025年合并毛利率为68%（0.68），与内部财务模型记载的0.62存在数值冲突。

## Evidence

| Source | Period | Scope | Value | Verbatim quote |
| --- | --- | --- | --- | --- |
| internal:financial-model.csv | 2025 | consolidated | 0.62 | 2025,consolidated,gross_margin,0.62 |
| external:public-bp.md | 2025 | consolidated | 0.68 | 2025年合并毛利率为68%。 |

## Deterministic comparison

- Type: `NUMERIC_CONFLICT`
- Delta: `0.06`
- Tolerance: `0`

## Independent review

内部证据逐字记录“2025,consolidated,gross_margin,0.62”，外部证据逐字记录“2025年合并毛利率为68%。”。两者的指标、2025 年期间、合并范围及归一化后的 ratio 口径相符，candidate.comparison 的 mismatched_fields 为空；左值 0.62、右值 0.68、delta 与 absolute_delta 均为 0.06、tolerance 为 0，因而支持 CONTRADICTION 及候选摘要所述数值冲突。EVIDENCE_AUDITOR 对两项断言均给出 E2/SUPPORTED；ASSUMPTION_BREAKER 提出的定义、合并边界和版本问题属于后续核查事项，不消除两份材料已记录的数值差异。arbitration.conflicts 为空，无需 resolutions。唯一保留项是内部断言日期缺乏 CSV 直接支持，已列为 MINOR。

- Review artifact SHA-256: `cd470eb0c80a3541b2bba7264ee5a1f1834b4c0927e0790d6f3cd440b5d2c6e0`

Scope: one evidence-bound numeric consistency check in the vertical slice.


## Specialist team

- Evidence assessments: 2
- Assumptions: 3
- Follow-up questions: 3
- Arbitration conflicts: 0

## Coverage matrix

| Dimension | Depth | Coverage | Business | Evidence |
| --- | --- | --- | --- | --- |
| finance | D3 | COVERED | CONTRADICTION | E2 |

Business conclusion: **NEEDS_WORK**

## Defense preparation

- Playbook: `output/defense-playbook.md`
- Playbook SHA-256: `f12bf424ce81f95a66ca7b0cf898fa0efe6663f935992786a1843a7601dd5e66`
