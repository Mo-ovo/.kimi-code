import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from runtime.budgets import BudgetExhausted, consume, new_budgets, set_elapsed
from runtime.inputs import verify_input_manifest
from runtime.package import sha256_file
from runtime.schemas import HEX_256, require_object, require_text
from runtime.store import atomic_write_json, controller_lock, read_json
from runtime.trace import append_event
from runtime.tree import InterrogationTree


class RevisionConflict(RuntimeError):
    pass


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class RunController:
    def __init__(self, project_root):
        self.project_root = Path(project_root).resolve()
        self.runtime_root = self.project_root / ".redteam"
        self.state_path = self.runtime_root / "state.json"
        self.tree_path = self.runtime_root / "tree.json"
        self.input_manifest_path = self.runtime_root / "input-manifest.json"
        self.trace_path = self.runtime_root / "trace.jsonl"
        self.trials_path = self.runtime_root / "trials.jsonl"
        self.lock_path = self.runtime_root / "controller.lock"

    def load_state(self):
        return read_json(self.state_path)

    def create(self, config, input_manifest, package_version, answer_book_hash=None):
        require_object(config, ("case_id", "response_mode", "budgets"), "run config")
        require_text(config, "case_id")
        if config["response_mode"] not in {"simulated", "interactive"}:
            raise ValueError(f"Invalid response_mode: {config['response_mode']}")
        if config["response_mode"] == "simulated" and not HEX_256.fullmatch(answer_book_hash or ""):
            raise ValueError("simulated runs require answer_book_hash")
        require_object(package_version, ("version", "package_hash"), "package_version")
        if not HEX_256.fullmatch(package_version["package_hash"]):
            raise ValueError("package_version requires a SHA-256 package_hash")
        budgets = new_budgets(config["budgets"])
        verify_input_manifest(self.project_root, input_manifest)
        with controller_lock(self.lock_path):
            if self.state_path.exists():
                raise RuntimeError("A run already exists in this project")
            now = utc_now()
            run_id = config.get("run_id", uuid.uuid4().hex)
            candidate_id = config.get("candidate_id", uuid.uuid4().hex)
            state = {
                "schema_version": "1.0",
                "case_id": config["case_id"],
                "run_id": run_id,
                "status": "IN_PROGRESS",
                "business_conclusion": None,
                "response_mode": config["response_mode"],
                "round": 0,
                "active_role": "controller",
                "next_step": "SELECT_NEXT_NODE",
                "state_revision": 0,
                "active_request_id": None,
                "candidate_id": candidate_id,
                "input_manifest_hash": input_manifest["manifest_hash"],
                "answer_book_hash": answer_book_hash,
                "package_version": dict(package_version),
                "budgets": budgets,
                "trials": [],
                "open_findings": [],
                "resolved_findings": [],
                "verified_artifacts": {},
                "exhaustion_reasons": [],
                "created_at": now,
                "updated_at": now,
            }
            atomic_write_json(self.input_manifest_path, input_manifest)
            atomic_write_json(self.tree_path, InterrogationTree().to_dict())
            state["verified_artifacts"] = {
                "input_manifest_file": sha256_file(self.input_manifest_path),
                "tree": sha256_file(self.tree_path),
            }
            atomic_write_json(self.state_path, state)
            append_event(
                self.trace_path,
                "RUN_CREATED",
                0,
                {"run_id": run_id, "candidate_id": candidate_id},
                {"response_mode": config["response_mode"], "package_version": package_version},
            )
            verify_input_manifest(self.project_root, input_manifest)
            return deepcopy(state)

    def commit(self, expected_revision, event_type, mutation=None, details=None, artifacts=None):
        with controller_lock(self.lock_path):
            state = self.load_state()
            if state["state_revision"] != expected_revision:
                raise RevisionConflict(
                    f"Expected revision {expected_revision}, found {state['state_revision']}"
                )
            verify_input_manifest(self.project_root, read_json(self.input_manifest_path))
            updated = deepcopy(state)
            if mutation is not None:
                mutation(updated)
            for name, value in (artifacts or {}).items():
                if name != "tree":
                    raise ValueError(f"Unknown controlled artifact: {name}")
                atomic_write_json(self.tree_path, value)
                updated["verified_artifacts"]["tree"] = sha256_file(self.tree_path)
            updated["state_revision"] += 1
            updated["updated_at"] = utc_now()
            atomic_write_json(self.state_path, updated)
            append_event(
                self.trace_path,
                event_type,
                updated["state_revision"],
                {
                    "run_id": updated["run_id"],
                    "candidate_id": updated["candidate_id"],
                    "active_request_id": updated["active_request_id"],
                },
                details,
            )
            verify_input_manifest(self.project_root, read_json(self.input_manifest_path))
            return deepcopy(updated)

    def update_tree(self, expected_revision, tree):
        return self.commit(expected_revision, "DECISION", details={"artifact": "tree"}, artifacts={"tree": tree.to_dict()})

    def dispatch(self, expected_revision, action, node_id=None, elapsed_seconds=None, active_role=None, next_step=None):
        def mutation(state):
            if state["status"] != "IN_PROGRESS":
                raise RuntimeError(f"Cannot dispatch while status is {state['status']}")
            if elapsed_seconds is not None:
                state["budgets"] = set_elapsed(state["budgets"], elapsed_seconds)
            state["budgets"] = consume(state["budgets"], action, node_id)
            if action == "ATTACK":
                state["round"] += 1
            state["active_request_id"] = f"REQ-{state['run_id']}-{state['state_revision'] + 1}"
            state["active_role"] = active_role or "worker"
            state["next_step"] = next_step or "WAIT_FOR_WORKER_RETURN"

        try:
            return self.commit(
                expected_revision,
                "DISPATCH",
                mutation,
                {"action": action, "node_id": node_id},
            )
        except BudgetExhausted as error:
            return self.exhaust(expected_revision, error.reasons, elapsed_seconds)

    def exhaust(self, expected_revision, reasons, elapsed_seconds=None):
        def mutation(state):
            if state["status"] != "IN_PROGRESS":
                raise RuntimeError(f"Cannot exhaust while status is {state['status']}")
            if elapsed_seconds is not None:
                state["budgets"] = set_elapsed(state["budgets"], elapsed_seconds)
            state["status"] = "EXHAUSTED"
            state["business_conclusion"] = "INCONCLUSIVE"
            state["active_role"] = "controller"
            state["next_step"] = "STOP"
            state["exhaustion_reasons"] = list(reasons)

        return self.commit(expected_revision, "BUDGET_EXHAUSTED", mutation, {"reasons": list(reasons)})

    def pause(self, expected_revision, reason="PLANNED", next_step=None):
        def mutation(state):
            if state["status"] != "IN_PROGRESS":
                raise RuntimeError(f"Cannot pause while status is {state['status']}")
            state["status"] = "PAUSED"
            state["pause_reason"] = reason
            state["resume_next_step"] = next_step or state["next_step"]
            state["next_step"] = "AWAITING_HUMAN_INPUT" if reason == "AWAITING_HUMAN_INPUT" else "RESUME"
            state["active_role"] = "founder" if reason == "AWAITING_HUMAN_INPUT" else "controller"

        return self.commit(expected_revision, "PAUSE", mutation, {"reason": reason})

    def resume(self, expected_revision):
        def mutation(state):
            if state["status"] != "PAUSED":
                raise RuntimeError(f"Cannot resume while status is {state['status']}")
            state["status"] = "IN_PROGRESS"
            state["active_role"] = "controller"
            state["next_step"] = state.get("resume_next_step", "SELECT_NEXT_NODE")
            state.pop("pause_reason", None)
            state.pop("resume_next_step", None)

        return self.commit(expected_revision, "RESUME", mutation)

    def complete(self, expected_revision, business_conclusion):
        if business_conclusion not in {"READY", "NEEDS_WORK"}:
            raise ValueError("business_conclusion must be READY or NEEDS_WORK")

        def mutation(state):
            if state["status"] != "IN_PROGRESS":
                raise RuntimeError(f"Cannot complete while status is {state['status']}")
            state["status"] = "COMPLETED"
            state["business_conclusion"] = business_conclusion
            state["active_role"] = "controller"
            state["next_step"] = "DELIVERED"

        return self.commit(expected_revision, "DELIVER", mutation, {"business_conclusion": business_conclusion})
