class GateError(ValueError):
    pass


def require_identity(value, state, role):
    expected = {
        "request_id": state["active_request_id"],
        "run_id": state["run_id"],
        "candidate_id": state["candidate_id"],
    }
    for field, expected_value in expected.items():
        if value.get(field) != expected_value:
            raise GateError(f"{field} does not match the active request")
    if value.get("role") != role:
        raise GateError(f"Expected role {role}")
