from runtime.schemas import EVIDENCE_LEVELS, require_object, require_text
from runtime.identity import require_identity

SUPPORT_STATUSES = {"SUPPORTED", "WEAK", "UNSUPPORTED"}


def evidence_rank(level):
    if level not in EVIDENCE_LEVELS:
        raise ValueError(f"Invalid evidence level: {level}")
    return int(level[1])


def effective_level(claimed, actual):
    return f"E{min(evidence_rank(claimed), evidence_rank(actual))}"


def validate_evidence_report(value, request, state):
    require_object(value, ("assessments", "findings"), "evidence report")
    require_identity(value, state, "EVIDENCE_AUDITOR")
    allowed_artifacts = {artifact["artifact_id"] for artifact in request["artifacts"]}
    request_assertions = {assertion["assertion_id"]: assertion for assertion in request["assertions"]}
    allowed_assertions = set(request_assertions)
    seen = set()
    for assessment in value["assessments"]:
        require_object(assessment, ("assertion_id", "claimed_level", "actual_level", "support_status", "evidence_refs", "rationale"), "evidence assessment")
        require_text(assessment, "rationale")
        if assessment["assertion_id"] not in allowed_assertions:
            raise ValueError(f"Unknown assessment assertion_id: {assessment['assertion_id']}")
        if assessment["assertion_id"] in seen:
            raise ValueError(f"Duplicate evidence assessment: {assessment['assertion_id']}")
        seen.add(assessment["assertion_id"])
        expected_claimed = request_assertions[assessment["assertion_id"]].get("claimed_level")
        if expected_claimed and assessment["claimed_level"] != expected_claimed:
            raise ValueError(f"claimed_level does not match the requested assertion: {assessment['assertion_id']}")
        if assessment["support_status"] not in SUPPORT_STATUSES:
            raise ValueError(f"Invalid support_status: {assessment['support_status']}")
        if not set(assessment["evidence_refs"]).issubset(allowed_artifacts):
            raise ValueError("Evidence assessment cites an artifact outside the request")
        assessment["effective_level"] = effective_level(assessment["claimed_level"], assessment["actual_level"])
    if seen != allowed_assertions:
        raise ValueError("Evidence Auditor must cover every requested assertion")
    return value
