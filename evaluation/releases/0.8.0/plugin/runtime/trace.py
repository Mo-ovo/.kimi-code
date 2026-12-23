from datetime import datetime, timezone

from runtime.store import append_jsonl, read_jsonl

EVENT_TYPES = {
    "RUN_CREATED", "DISPATCH", "RETURN", "GATE_PASS", "GATE_FAIL", "DECISION",
    "PAUSE", "RESUME", "DELIVER", "BUDGET_EXHAUSTED", "RECOVERY",
}


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def append_event(path, event_type, state_revision, correlation=None, details=None):
    if event_type not in EVENT_TYPES:
        raise ValueError(f"Unknown trace event type: {event_type}")
    records = read_jsonl(path)
    event = {
        "event_sequence": len(records) + 1,
        "timestamp": utc_now(),
        "event_type": event_type,
        "state_revision": state_revision,
        "correlation": correlation or {},
        "details": details or {},
    }
    append_jsonl(path, event)
    return event
