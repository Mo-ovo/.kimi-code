# RedTeam DD Vertical Slice Report

- Run ID: `MINI-RUN-001`
- Candidate ID: `MINI-CANDIDATE-001`
- Finding ID: `F-GM-NUMERIC-CONFLICT-001`
- Business status: **CONTRADICTION**
- Independent review: **ACCEPT**

## Finding

同一公司2025年合并毛利率存在数值冲突：内部财务模型为62%（0.62），外部公开BP为68%（0.68）。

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

The controller binding, run_id, candidate_id, and candidate_hash are consistent. The cited internal CSV and external BP contain the candidate's verbatim quotes and support a company gross_margin comparison for 2025 at consolidated scope, normalized to ratio values 0.62 and 0.68 (62% and 68%). The comparison fields match, mismatched_fields is empty, and the recorded zero-tolerance comparison reports delta and absolute_delta of 0.06 with CONTRADICTION. The NUMERIC_CONFLICT finding and Chinese summary therefore follow from the cited evidence; no open BLOCKING or MAJOR delivery finding remains.

- Review artifact SHA-256: `42be89aa27b498a883aacc5d5f0d0ca16ef8969f4ecd33ee95d0959a3d71e678`

Scope: one evidence-bound numeric consistency check in the vertical slice.
