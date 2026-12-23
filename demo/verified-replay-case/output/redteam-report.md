# RedTeam DD Vertical Slice Report

- Run ID: `VERIFIED-RUN-001`
- Candidate ID: `VERIFIED-CANDIDATE-001`
- Finding ID: `F-GM-001`
- Business status: **CONTRADICTION**
- Independent review: **ACCEPT**

## Finding

对外BP与内部财务模型对2025年合并毛利率的记载分别为68%和62%。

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

两份材料的期间、单位和合并口径一致，Python计算的数值差异及原文引用均支持该冲突候选。

- Review artifact SHA-256: `f0ceb1467c881826813521be64a5edfb516c1e53e2a993aaa9457e6859ed20d6`

Scope: one evidence-bound numeric consistency check in the vertical slice.


## Specialist team

- Evidence assessments: 2
- Assumptions: 1
- Follow-up questions: 1
- Arbitration conflicts: 0

## Coverage matrix

| Dimension | Depth | Coverage | Business | Evidence |
| --- | --- | --- | --- | --- |
| finance | D3 | COVERED | CONTRADICTION | E1 |

Business conclusion: **NEEDS_WORK**

## Defense preparation

- Playbook: `output/defense-playbook.md`
- Playbook SHA-256: `a0b75aa48aadfd3827816e8952c111c1309731a29fd676c73fc16ef79245864a`
