from collections import defaultdict
from copy import deepcopy

from runtime.schemas import fact_signature

ISSUE_ROUTES = {
    "NUMERIC_CONFLICT": "CONTRADICTION_HUNTER",
    "STATUS_CONFLICT": "CONTRADICTION_HUNTER",
    "TEMPORAL_CONFLICT": "CONTRADICTION_HUNTER",
    "SCOPE_DRIFT": "CONTRADICTION_HUNTER",
    "DISCLOSURE_MISMATCH": "CONTRADICTION_HUNTER",
    "EVIDENCE_INVALID": "EVIDENCE_AUDITOR",
    "EVIDENCE_LEVEL_CONFLICT": "EVIDENCE_AUDITOR",
    "UNSUPPORTED": "EVIDENCE_AUDITOR",
    "ASSUMPTION": "ASSUMPTION_BREAKER",
}


def route_issue(issue_type):
    return ISSUE_ROUTES.get(issue_type, "CONFLICTED")


def audit_findings(evidence_result, assertions, dimension):
    assertion_map = {assertion["assertion_id"]: assertion for assertion in assertions}
    findings = []
    for assessment in evidence_result["assessments"]:
        unsupported = assessment["support_status"] == "UNSUPPORTED"
        downgraded = assessment["effective_level"] != assessment["claimed_level"]
        if not unsupported and not downgraded:
            continue
        assertion = assertion_map[assessment["assertion_id"]]
        findings.append(
            {
                "finding_id": f"AUDIT-{assessment['assertion_id']}",
                "node_id": evidence_result.get("node_id"),
                "trial_id": f"TRIAL-{evidence_result['request_id']}",
                "trial_ids": [f"TRIAL-{evidence_result['request_id']}"],
                "type": "UNSUPPORTED" if unsupported else "EVIDENCE_LEVEL_CONFLICT",
                "business_status": "UNSUPPORTED" if unsupported else "WEAK",
                "severity_candidate": "MAJOR" if unsupported else "MINOR",
                "evidence_refs": assessment["evidence_refs"],
                "contributor_roles": ["EVIDENCE_AUDITOR"],
                "review_status": "PENDING",
                "fact": {field: assertion.get(field) for field in ("subject", "metric", "period", "scope", "unit")},
                "dimension": dimension,
                "rationale": assessment["rationale"],
            }
        )
    return findings


def statuses_conflict(first, second):
    if first == second or first == "WEAK" or second == "WEAK":
        return False
    if "CONFLICTED" in {first, second}:
        return True
    return (first == "PASS") != (second == "PASS") and "PASS" in {first, second}


def arbitrate(candidates):
    groups = defaultdict(list)
    for candidate in candidates:
        groups[fact_signature(candidate["fact"])].append(candidate)
    canonical = []
    conflicts = []
    related_groups = []
    for group in groups.values():
        unique = []
        for candidate in group:
            duplicate = next(
                (
                    existing for existing in unique
                    if existing["type"] == candidate["type"]
                    and existing["business_status"] == candidate["business_status"]
                    and set(existing["evidence_refs"]) == set(candidate["evidence_refs"])
                ),
                None,
            )
            if duplicate:
                duplicate["contributor_roles"] = sorted(set(duplicate["contributor_roles"]) | set(candidate["contributor_roles"]))
                duplicate["trial_ids"] = sorted(set(duplicate.get("trial_ids", [])) | set(candidate.get("trial_ids", [])))
            else:
                unique.append(deepcopy(candidate))
        accepted = []
        for candidate in unique:
            conflicting = [existing for existing in accepted if statuses_conflict(existing["business_status"], candidate["business_status"])]
            if conflicting:
                conflicts.append(
                    {
                        "conflict_id": f"CONFLICT-{candidate['finding_id']}",
                        "status": "CONFLICTED",
                        "finding_ids": sorted(item["finding_id"] for item in conflicting + [candidate]),
                        "reason": "Mutually exclusive business statuses require independent review",
                    }
                )
            else:
                accepted.append(candidate)
        canonical.extend(accepted)
        if len(unique) > 1:
            related_groups.append({"finding_ids": [item["finding_id"] for item in unique]})
    return {"canonical_findings": canonical, "conflicts": conflicts, "related_groups": related_groups}
