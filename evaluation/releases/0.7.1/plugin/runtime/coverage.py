from copy import deepcopy

from runtime.evidence import effective_level
from runtime.schemas import validate_coverage_cell


def complete_check(cell, check_id, review_status="ACCEPTED"):
    if check_id not in cell["required_check_ids"]:
        raise ValueError(f"Unknown required check_id: {check_id}")
    updated = deepcopy(cell)
    if check_id not in updated["completed_check_ids"]:
        updated["completed_check_ids"].append(check_id)
        updated["completed_check_ids"].sort()
    if set(updated["completed_check_ids"]) == set(updated["required_check_ids"]):
        updated["coverage_status"] = "COVERED"
    elif updated["completed_check_ids"]:
        updated["coverage_status"] = "PARTIAL"
    updated["review_status"] = review_status
    return validate_coverage_cell(updated)


def downgrade_evidence(cell, claimed_level, actual_level):
    updated = deepcopy(cell)
    updated["evidence_level"] = effective_level(claimed_level, actual_level)
    return validate_coverage_cell(updated)


def convergence(cells):
    reasons = []
    for cell in cells:
        label = f"{cell['dimension']}:{cell['depth']}"
        if cell["coverage_status"] != "COVERED":
            reasons.append(f"NOT_COVERED:{label}")
        if cell["review_status"] in {"PENDING", "CONFLICTED", "REVISE"}:
            reasons.append(f"REVIEW_{cell['review_status']}:{label}")
        if cell["business_status"] == "CONFLICTED":
            reasons.append(f"BUSINESS_CONFLICTED:{label}")
    return {"converged": not reasons, "reasons": reasons}


def business_conclusion(cells):
    convergence_result = convergence(cells)
    if not convergence_result["converged"]:
        return {"workflow_status": "EXHAUSTED", "business_conclusion": "INCONCLUSIVE", "reasons": convergence_result["reasons"]}
    needs_work = any(cell["business_status"] in {"CONTRADICTION", "UNSUPPORTED", "CONFLICTED"} for cell in cells)
    for dimension in ("technology", "finance"):
        d3 = [cell for cell in cells if cell["dimension"] == dimension and cell["depth"] == "D3"]
        if not d3 or not any(cell["evidence_level"] == "E3" for cell in d3):
            needs_work = True
    return {
        "workflow_status": "COMPLETED",
        "business_conclusion": "NEEDS_WORK" if needs_work else "READY",
        "reasons": [],
    }
