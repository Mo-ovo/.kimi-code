# Defense Playbook

**Confirmed contradiction:** The frozen, accepted finance finding records a `NUMERIC_CONFLICT` for the company's 2025 consolidated gross-margin ratio, with `MAJOR` as a candidate severity. The permitted evidence references are `external:public-bp.md` and `internal:financial-model.csv`. Coverage is recorded as `COVERED` at D3/E2, and both required checks are recorded as completed. This confirms the contradiction at the review-metadata level; it does not establish which figure is correct, the direction of the discrepancy, its root cause, or its final materiality.

**Unsupported claims:** The projection identifies no separate unsupported claim. It would be unsupported to assert that either source is erroneous or authoritative, that a particular replacement gross-margin figure is correct, that the discrepancy is intentional, or that a restatement or specific financial impact is required. Candidate severity must not be presented as a finalized impact assessment.

## Evidence gaps

The following items are not available in the coach projection; this does not establish that they do not exist elsewhere:

- The exact gross-margin values, precise source locations, and supporting excerpts needed to compare the two permitted sources.
- The numerator and denominator definitions, calculation inputs, consolidation perimeter, accounting policies, and confirmation that both sources use the same 2025 period boundaries and ratio presentation.
- An independent recomputation or documented reconciliation explaining whether the conflict reflects an error, a definition difference, a scope difference, or a timing difference.
- A validated corrected value, identified root cause, quantified materiality assessment, or determination of downstream effects on other claims.
- The underlying evidence contents and attacker reasoning, neither of which was accessed for this guidance. Independent verification therefore cannot go beyond the accepted finding metadata.

## Response strategy

1. **Acknowledge the narrow issue.** Accept that the frozen review records a numeric conflict; do not deny it merely because the coach projection omits the values. Prioritize review because severity is a `MAJOR` candidate, while avoiding any claim of finalized materiality.
2. **Preserve provenance and compare like with like.** Have the finance and accounting owners extract the exact values and locations from `external:public-bp.md` and `internal:financial-model.csv`, then document each source's definitions, period, consolidation perimeter, inputs, and approval status.
3. **Recompute and reconcile.** Independently recompute both figures on a common basis. Record every adjustment and distinguish a genuine calculation or transcription error from a legitimate definition, scope, or timing difference. Do not select a preferred number before this reconciliation.
4. **Correct through governance.** If an error is confirmed, determine the authoritative source, approve a corrected value, and amend affected materials through the appropriate review and disclosure controls. If the difference is legitimate, document the reconciliation and clarify the presentation so the figures are not misleadingly compared.
5. **Use a bounded interim response.** State: “The frozen review records an accepted numeric conflict concerning 2025 consolidated gross margin between the public business plan and the internal financial model. We will reconcile the source values, definitions, period boundaries, and consolidation scope before identifying a corrected figure. The supplied projection establishes neither the correct value nor the root cause.”
6. **Define closure evidence.** Close the issue only after the reconciliation is traceable to both permitted evidence references, calculations have been independently checked, any corrections have been approved and propagated, downstream claims have been reviewed, and the final severity and disclosure decisions have been documented.
