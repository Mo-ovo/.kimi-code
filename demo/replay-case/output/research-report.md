# RedTeam DD Vertical Slice Report

- Run ID: `MINI-RUN-001`
- Candidate ID: `MINI-CANDIDATE-001`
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

- Review artifact SHA-256: `039a43c3a0209441db65174d329981b1d1cfa4b3d15efb9ba6faadc9ca5be658`

Scope: one evidence-bound numeric consistency check in the vertical slice.
