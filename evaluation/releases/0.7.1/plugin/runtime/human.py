from datetime import datetime, timezone
from pathlib import Path

from runtime.identity import GateError
from runtime.inputs import validate_assertion_evidence, validate_evidence_refs
from runtime.responder import response_hash
from runtime.schemas import require_object, require_text, validate_assertion
from runtime.store import atomic_write_json, read_json


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class HumanMixin:
    def pause_for_human(self):
        state = self.controller.load_state()
        if self.config.get("response_mode") != "interactive":
            return None
        if state.get("pending_human_response"):
            return None
        checkpoints_root = self.controller.runtime_root / "checkpoints"
        existing = sorted(path for path in checkpoints_root.iterdir() if path.is_dir()) if checkpoints_root.exists() else []
        checkpoint_id = f"HCP-{len(existing) + 1:03d}"
        checkpoint_root = checkpoints_root / checkpoint_id
        output_path = checkpoint_root / "human-response.json"
        request = {
            "schema_version": "1.0",
            "checkpoint_id": checkpoint_id,
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "question_id": self.seed["question_id"],
            "question": self.seed["question"],
            "target": self.seed["target"],
            "expected_evidence_fields": self.config.get("human_evidence_fields", ["artifact_id", "verbatim_quote", "source_hash"]),
            "output_path": str(output_path),
            "instructions": "Batch answers and evidence are accepted only at this checkpoint. Unknown facts must remain 无法确认.",
        }
        atomic_write_json(checkpoint_root / "response-request.json", request)
        state = self.controller.pause(
            state["state_revision"],
            reason="AWAITING_HUMAN_INPUT",
            next_step="PROCESS_HUMAN_RESPONSE",
        )

        def mutation(updated):
            updated["active_checkpoint_id"] = checkpoint_id
            updated["human_checkpoint_ids"] = updated.get("human_checkpoint_ids", []) + [checkpoint_id]

        state = self.controller.commit(state["state_revision"], "DECISION", mutation, {"checkpoint_id": checkpoint_id})
        return {"next_step": "AWAITING_HUMAN_INPUT", "request": request, "state": state}

    def submit_human_response(self, artifact_path):
        state = self.controller.load_state()
        if state["status"] != "PAUSED" or state["next_step"] != "AWAITING_HUMAN_INPUT":
            raise GateError("No human response checkpoint is awaiting input")
        checkpoint_id = state.get("active_checkpoint_id")
        checkpoint_root = self.controller.runtime_root / "checkpoints" / checkpoint_id
        request = read_json(checkpoint_root / "response-request.json")
        expected = Path(request["output_path"]).resolve()
        if Path(artifact_path).resolve() != expected:
            raise GateError(f"Human response must be written to {expected}")
        response = read_json(expected)
        require_object(response, ("checkpoint_id", "question_id", "actor", "answer", "evidence_refs", "assertions"), "human response")
        if response["checkpoint_id"] != checkpoint_id or response["question_id"] != self.seed["question_id"]:
            raise GateError("Human response checkpoint or question_id mismatch")
        require_text(response, "actor")
        require_text(response, "answer")
        manifest = read_json(self.manifest_path)
        validate_evidence_refs(response["evidence_refs"], manifest)
        assertions = []
        for assertion in response["assertions"]:
            validated = validate_assertion(assertion)
            if validated["artifact_id"] not in response["evidence_refs"]:
                raise GateError("Human assertion artifact is not listed in evidence_refs")
            validate_assertion_evidence(self.project_root, validated, manifest)
            assertions.append(validated)
        normalized = {
            "checkpoint_id": checkpoint_id,
            "question_id": response["question_id"],
            "response_mode": "interactive",
            "responder_backend": "founder",
            "status": "ANSWERED" if assertions else "UNSUPPORTED",
            "actor": response["actor"],
            "answer": response["answer"],
            "evidence_refs": response["evidence_refs"],
            "assertions": assertions,
            "submitted_at": response.get("submitted_at", utc_now()),
        }
        normalized["response_hash"] = response_hash(normalized)
        atomic_write_json(expected, normalized)
        state = self.controller.resume(state["state_revision"])

        def mutation(updated):
            updated["pending_human_response"] = str(expected)
            updated["active_checkpoint_id"] = None
            updated["active_role"] = "controller"
            updated["next_step"] = "SELECT_NEXT_NODE"

        self.controller.commit(state["state_revision"], "DECISION", mutation, {"checkpoint_id": checkpoint_id, "response_hash": normalized["response_hash"]})
        return self.dispatch_attack()
