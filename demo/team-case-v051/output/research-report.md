# RedTeam DD Vertical Slice Report

- Run ID: `TEAM-RUN-001`
- Candidate ID: `TEAM-CANDIDATE-001`
- Finding ID: `F-GM-NUMERIC-CONFLICT`
- Business status: **CONTRADICTION**
- Independent review: **ACCEPT**

## Finding

内部财务模型记载2025年合并毛利率为62%，外部公开BP记载为68%；两者的主体、指标、期间、合并口径及比例单位一致，构成候选数值冲突。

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

internal:financial-model.csv contains the verbatim row ‘2025,consolidated,gross_margin,0.62’, supporting A-GM-INTERNAL. external:public-bp.md is dated 2026-01-15 and states verbatim ‘2025年合并毛利率为68%。’, supporting A-GM-EXTERNAL as 0.68. The assertions align on subject=company, metric=gross_margin, period=2025, scope=consolidated, and unit=ratio; thus the recorded empty mismatched_fields list, delta and absolute_delta of 0.06, zero tolerance, and CONTRADICTION verdict are consistent with the cited evidence. The summary properly reports a candidate numeric conflict rather than claiming reconciliation or independent third-party verification. No arbitration conflicts require resolutions, and no BLOCKING or MAJOR delivery issue remains.

- Review artifact SHA-256: `1d6573eca2e322c9449c55874a46b21a0ae7a9b7da31eca9c9b2d12dfc5f2382`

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