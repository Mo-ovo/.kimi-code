from copy import deepcopy

LIMIT_KEYS = (
    "max_elapsed_seconds",
    "max_attack_rounds",
    "max_nodes",
    "max_retries_per_node",
    "max_review_rounds",
)


class BudgetExhausted(RuntimeError):
    def __init__(self, reasons):
        self.reasons = list(reasons)
        super().__init__(", ".join(self.reasons))


def validate_limits(limits):
    if not isinstance(limits, dict):
        raise ValueError("budget limits must be an object")
    for key in LIMIT_KEYS:
        if key not in limits or not isinstance(limits[key], int) or limits[key] < 0:
            raise ValueError(f"{key} must be a non-negative integer")
    return dict(limits)


def new_budgets(limits):
    validate_limits(limits)
    return {
        "limits": dict(limits),
        "used": {
            "elapsed_seconds": 0,
            "attack_rounds": 0,
            "nodes": 0,
            "review_rounds": 0,
            "retries_by_node": {},
        },
    }


def exhaustion_reasons(budgets, action, node_id=None):
    limits = budgets["limits"]
    used = budgets["used"]
    reasons = []
    if used["elapsed_seconds"] >= limits["max_elapsed_seconds"]:
        reasons.append("MAX_ELAPSED_SECONDS")
    if action == "ATTACK" and used["attack_rounds"] >= limits["max_attack_rounds"]:
        reasons.append("MAX_ATTACK_ROUNDS")
    if action == "ADD_NODE" and used["nodes"] >= limits["max_nodes"]:
        reasons.append("MAX_NODES")
    if action == "REVIEW" and used["review_rounds"] >= limits["max_review_rounds"]:
        reasons.append("MAX_REVIEW_ROUNDS")
    if action == "RETRY":
        if not node_id:
            raise ValueError("RETRY requires node_id")
        retries = used["retries_by_node"].get(node_id, 0)
        if retries >= limits["max_retries_per_node"]:
            reasons.append("MAX_RETRIES_PER_NODE")
    return reasons


def require_available(budgets, action, node_id=None):
    reasons = exhaustion_reasons(budgets, action, node_id)
    if reasons:
        raise BudgetExhausted(reasons)


def consume(budgets, action, node_id=None):
    require_available(budgets, action, node_id)
    updated = deepcopy(budgets)
    used = updated["used"]
    if action == "ATTACK":
        used["attack_rounds"] += 1
    elif action == "ADD_NODE":
        used["nodes"] += 1
    elif action == "REVIEW":
        used["review_rounds"] += 1
    elif action == "RETRY":
        used["retries_by_node"][node_id] = used["retries_by_node"].get(node_id, 0) + 1
    elif action == "DELIVERY":
        pass
    else:
        raise ValueError(f"Unknown budget action: {action}")
    return updated


def set_elapsed(budgets, elapsed_seconds):
    if not isinstance(elapsed_seconds, int) or elapsed_seconds < 0:
        raise ValueError("elapsed_seconds must be a non-negative integer")
    if elapsed_seconds < budgets["used"]["elapsed_seconds"]:
        raise ValueError("elapsed_seconds cannot move backwards")
    updated = deepcopy(budgets)
    updated["used"]["elapsed_seconds"] = elapsed_seconds
    return updated
