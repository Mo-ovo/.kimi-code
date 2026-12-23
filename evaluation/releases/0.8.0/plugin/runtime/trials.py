import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from runtime.schemas import require_object, require_text
from runtime.store import append_jsonl, read_jsonl


class TrialError(ValueError):
    pass


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def attack_spec_hash(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class TrialStore:
    def __init__(self, path):
        self.path = Path(path)

    def records(self):
        return read_jsonl(self.path)

    def start_trial(self, value):
        require_object(value, ("trial_id", "node_id", "role", "attack_spec"), "trial")
        for field in ("trial_id", "node_id", "role"):
            require_text(value, field)
        if any(record.get("trial_id") == value["trial_id"] and record["event"] == "TRIAL_STARTED" for record in self.records()):
            raise TrialError(f"Duplicate trial_id: {value['trial_id']}")
        record = {
            "event": "TRIAL_STARTED",
            "timestamp": utc_now(),
            **value,
            "attack_spec_hash": attack_spec_hash(value["attack_spec"]),
        }
        append_jsonl(self.path, record)
        return record

    def start_attempt(self, trial_id, attempt_id, reason):
        values = {"trial_id": trial_id, "attempt_id": attempt_id, "reason": reason}
        for field in values:
            require_text(values, field)
        trials = {record["trial_id"] for record in self.records() if record["event"] == "TRIAL_STARTED"}
        if trial_id not in trials:
            raise TrialError(f"Unknown trial_id: {trial_id}")
        if any(record.get("attempt_id") == attempt_id for record in self.records()):
            raise TrialError(f"Duplicate attempt_id: {attempt_id}")
        record = {
            "event": "ATTEMPT_STARTED",
            "timestamp": utc_now(),
            "trial_id": trial_id,
            "attempt_id": attempt_id,
            "reason": reason,
        }
        append_jsonl(self.path, record)
        return record

    def summary(self):
        records = self.records()
        return {
            "trial_count": sum(record["event"] == "TRIAL_STARTED" for record in records),
            "attempt_count": sum(record["event"] == "ATTEMPT_STARTED" for record in records),
        }
