from runtime.schemas import DEPTHS, DIMENSIONS, question_fingerprint, require_object, require_text
from runtime.identity import require_identity


def validate_assumption_report(value, request, state):
    require_object(value, ("assumptions", "questions"), "assumption report")
    require_identity(value, state, "ASSUMPTION_BREAKER")
    allowed_artifacts = {artifact["artifact_id"] for artifact in request["artifacts"]}
    question_ids = set()
    for assumption in value["assumptions"]:
        require_object(assumption, ("assumption_id", "statement", "basis_refs", "rationale"), "assumption")
        require_text(assumption, "statement")
        require_text(assumption, "rationale")
        if not set(assumption["basis_refs"]).issubset(allowed_artifacts):
            raise ValueError("Assumption cites an artifact outside the request")
    for question in value["questions"]:
        fields = ("question_id", "canonical_question", "question", "target", "expected_evidence_fields", "dimension", "depth_level")
        require_object(question, fields, "follow-up question")
        for field in ("question_id", "canonical_question", "question"):
            require_text(question, field)
        if question["question_id"] in question_ids:
            raise ValueError(f"Duplicate follow-up question_id: {question['question_id']}")
        question_ids.add(question["question_id"])
        if question["dimension"] not in DIMENSIONS or question["depth_level"] not in DEPTHS:
            raise ValueError("Follow-up question has an invalid dimension or depth")
        require_object(question["target"], ("subject", "metric", "period", "scope", "unit"), "question target")
        if not question["expected_evidence_fields"]:
            raise ValueError("Follow-up question must bind expected evidence fields")
        question["question_fingerprint"] = question_fingerprint(question["canonical_question"], question["target"])
        if "answer" in question or "verdict" in question:
            raise ValueError("Assumption Breaker must not answer or adjudicate its own question")
    return value
