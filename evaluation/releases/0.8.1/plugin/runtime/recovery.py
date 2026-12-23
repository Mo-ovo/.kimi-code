import json
import shutil
import uuid
from pathlib import Path

from runtime.inputs import InputError, verify_input_manifest
from runtime.package import sha256_file
from runtime.store import atomic_write_text, read_json, read_jsonl
from runtime.trace import append_event

BUCKETS = ("Verified", "Pending", "Running", "Missing", "Inconsistent")


class RecoveryError(RuntimeError):
    pass


def verified_artifact_paths(controller, state):
    round_root = controller.runtime_root / "rounds" / str(state["round"])
    delivery = controller.runtime_root / "delivery"
    output = controller.project_root / "output"
    return {
        "tree": controller.tree_path,
        "input_manifest_file": controller.input_manifest_path,
        "candidate": round_root / "candidate.json",
        "review": round_root / "review.json",
        "coverage": round_root / "coverage.json",
        "evidence_auditor": round_root / "evidence.json",
        "assumption_breaker": round_root / "assumptions.json",
        "report": output / "research-report.md",
        "redteam_report": output / "redteam-report.md",
        "defense_playbook": output / "defense-playbook.md",
        "coach_return": delivery / "coach-return.json",
        "delivery_package": delivery / "delivery-package.json",
        "delivery_review": delivery / "delivery-review.json",
        "delivery_manifest": output / "delivery-manifest.json",
    }


def repair_trace(controller, state):
    path = controller.trace_path
    if not path.exists():
        return {"repaired": False, "quarantine": None}
    original = path.read_bytes()
    text = original.decode("utf-8")
    lines = text.splitlines()
    valid = []
    repaired = False
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            if index == len(lines) - 1:
                repaired = True
                continue
            raise RecoveryError(f"Trace has an invalid non-trailing line: {index + 1}") from error
        if record.get("state_revision", 0) > state["state_revision"]:
            repaired = True
            continue
        valid.append(record)
    if not repaired:
        return {"repaired": False, "quarantine": None}
    quarantine_root = controller.runtime_root / "quarantine"
    quarantine_root.mkdir(parents=True, exist_ok=True)
    quarantine = quarantine_root / f"trace-original-{uuid.uuid4().hex}.jsonl"
    quarantine.write_bytes(original)
    atomic_write_text(path, "".join(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for record in valid))
    append_event(
        path,
        "RECOVERY",
        state["state_revision"],
        {"run_id": state["run_id"], "candidate_id": state["candidate_id"]},
        {"repaired_trace": True, "quarantine": quarantine.name},
    )
    return {"repaired": True, "quarantine": str(quarantine)}


def reconcile(project_root, package_version, worker_records=None, repair=True):
    from runtime.controller import RunController

    controller = RunController(project_root)
    state = controller.load_state()
    buckets = {name: [] for name in BUCKETS}
    blocked = False
    if state["package_version"] != package_version:
        buckets["Inconsistent"].append("ANCHOR:PACKAGE_VERSION")
        blocked = True
    try:
        verify_input_manifest(controller.project_root, read_json(controller.input_manifest_path))
        buckets["Verified"].append("ANCHOR:RAW_INPUTS")
    except (InputError, KeyError, ValueError) as error:
        buckets["Inconsistent"].append(f"ANCHOR:RAW_INPUTS:{error}")
        blocked = True
    paths = verified_artifact_paths(controller, state)
    verified_paths = set()
    for name, expected_hash in state.get("verified_artifacts", {}).items():
        path = paths.get(name)
        if path is None:
            buckets["Inconsistent"].append(f"ARTIFACT_UNKNOWN:{name}")
            blocked = True
            continue
        verified_paths.add(path.resolve())
        if not path.exists():
            buckets["Missing"].append(name)
            blocked = True
        elif sha256_file(path) == expected_hash:
            buckets["Verified"].append(name)
        else:
            buckets["Inconsistent"].append(name)
            blocked = True
    for root in (controller.runtime_root / "rounds", controller.runtime_root / "delivery"):
        if root.exists():
            for path in root.rglob("*.json"):
                if path.resolve() not in verified_paths:
                    buckets["Pending"].append(str(path.relative_to(controller.project_root)))
    for worker in worker_records or []:
        status = worker.get("status", "Pending")
        bucket = "Running" if status == "RUNNING" else "Pending"
        buckets[bucket].append(worker.get("request_id", "UNKNOWN_WORKER"))
    if state.get("active_request_id") and not worker_records and state["status"] == "IN_PROGRESS":
        buckets["Pending"].append(f"ACTIVE_REQUEST:{state['active_request_id']}")
    trace_repair = repair_trace(controller, state) if repair else {"repaired": False, "quarantine": None}
    read_jsonl(controller.trace_path)
    if state["status"] in {"COMPLETED", "EXHAUSTED", "CANCELLED"}:
        can_resume = False
    else:
        can_resume = not blocked
    return {
        "status": "BLOCKED" if blocked else "VERIFIED",
        "can_resume": can_resume,
        "blocked": blocked,
        "state_status": state["status"],
        "state_revision": state["state_revision"],
        "next_step": state["next_step"],
        "buckets": buckets,
        "trace_repaired": trace_repair["repaired"],
        "trace_quarantine": trace_repair["quarantine"],
    }


def quarantine_stale_artifact(project_root, artifact_path, reason):
    from runtime.controller import RunController

    controller = RunController(project_root)
    state = controller.load_state()
    path = Path(artifact_path).resolve()
    allowed_roots = [controller.runtime_root / "rounds", controller.runtime_root / "delivery"]
    if not any(path.is_relative_to(root.resolve()) for root in allowed_roots):
        raise RecoveryError("Only round or delivery artifacts can be quarantined")
    artifact = read_json(path)
    current_ids = {state.get("active_request_id")}
    batch = state.get("batch", {})
    current_ids.update(batch.get("request_ids", {}).values())
    if artifact.get("candidate_id") == state["candidate_id"] and artifact.get("request_id") in current_ids:
        raise RecoveryError("Active artifact cannot be quarantined as stale")
    quarantine_root = controller.runtime_root / "quarantine"
    quarantine_root.mkdir(parents=True, exist_ok=True)
    destination = quarantine_root / f"{path.stem}-{uuid.uuid4().hex}{path.suffix}"
    shutil.move(str(path), str(destination))
    return {
        "status": "QUARANTINED",
        "artifact": str(destination),
        "reason": reason,
        "state_revision": state["state_revision"],
        "retry_budget_changed": False,
    }
