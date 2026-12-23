from runtime.identity import GateError, require_identity

ROLE_AGENTS = {
    "CONTRADICTION_HUNTER": "redteam-dd-contradiction-hunter",
    "EVIDENCE_AUDITOR": "redteam-dd-evidence-auditor",
    "ASSUMPTION_BREAKER": "redteam-dd-assumption-breaker",
}
OUTPUT_FILES = {
    "CONTRADICTION_HUNTER": "attack.json",
    "EVIDENCE_AUDITOR": "evidence.json",
    "ASSUMPTION_BREAKER": "assumptions.json",
}
REQUEST_FILES = {
    "CONTRADICTION_HUNTER": "attack-request.json",
    "EVIDENCE_AUDITOR": "evidence-request.json",
    "ASSUMPTION_BREAKER": "assumptions-request.json",
}
REQUIRED_OUTPUTS = {
    "CONTRADICTION_HUNTER": ["request_id", "batch_id", "run_id", "candidate_id", "node_id", "role", "external_assertion", "candidate"],
    "EVIDENCE_AUDITOR": ["request_id", "batch_id", "run_id", "candidate_id", "role", "assessments", "findings"],
    "ASSUMPTION_BREAKER": ["request_id", "batch_id", "run_id", "candidate_id", "role", "assumptions", "questions"],
}


def initial_batch(state, roles):
    batch_id = state["active_request_id"]
    return {
        "batch_id": batch_id,
        "required_roles": list(roles),
        "returned_roles": [],
        "request_ids": {role: f"{batch_id}:{role}" for role in roles},
        "status": "PENDING",
    }


def require_parallel_identity(value, state, role):
    batch = state.get("batch")
    if not batch or batch["batch_id"] != state["active_request_id"]:
        raise GateError("No active parallel batch matches the submission")
    require_identity(
        value,
        {**state, "active_request_id": batch["request_ids"][role]},
        role,
    )
    if value.get("batch_id") != batch["batch_id"]:
        raise GateError("batch_id does not match the active parallel batch")


def role_request(base, state, role):
    batch = state["batch"]
    round_root = base["round_root"]
    request = {
        **base,
        "request_id": batch["request_ids"][role],
        "batch_id": batch["batch_id"],
        "role": role,
        "agent_type": ROLE_AGENTS[role],
        "output_path": str(round_root / OUTPUT_FILES[role]),
        "request_path": str(round_root / REQUEST_FILES[role]),
        "required_output": REQUIRED_OUTPUTS[role],
    }
    request.pop("round_root", None)
    return request


def register_return(batch, role):
    if role not in batch["required_roles"]:
        raise GateError(f"Role is not part of the active batch: {role}")
    if role in batch["returned_roles"]:
        raise GateError(f"Duplicate role return: {role}")
    updated = {**batch, "returned_roles": sorted(batch["returned_roles"] + [role])}
    if set(updated["returned_roles"]) == set(updated["required_roles"]):
        updated["status"] = "COMPLETE"
    return updated


def pending_roles(batch):
    return [role for role in batch["required_roles"] if role not in batch["returned_roles"]]
