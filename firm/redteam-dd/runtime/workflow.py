import json
from pathlib import Path

from runtime.controller import RunController
from runtime.inputs import artifact_map, build_input_manifest, validate_assertion_evidence, verify_input_manifest
from runtime.numeric import compare_numeric
from runtime.package import sha256_file
from runtime.responder import AnswerBook
from runtime.schemas import require_object, require_text, validate_assertion, validate_finding
from runtime.store import atomic_write_json, read_json
from runtime.trials import TrialStore
from runtime.tree import InterrogationTree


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


def render_recorded(value, bindings):
    if isinstance(value, dict):
        return {key: render_recorded(item, bindings) for key, item in value.items()}
    if isinstance(value, list):
        return [render_recorded(item, bindings) for item in value]
    if isinstance(value, str):
        for key, replacement in bindings.items():
            value = value.replace(key, replacement)
        return value
    return value


class VerticalSliceWorkflow:
    def __init__(self, project_root):
        self.project_root = Path(project_root).resolve()
        self.controller = RunController(self.project_root)
        self.config = read_json(self.project_root / "case.json")
        self.seed = self.config["seed_question"]
        self.manifest_path = self.controller.input_manifest_path

    def seed_node(self):
        return {
            "node_id": self.seed["node_id"],
            "parent_id": None,
            "canonical_question": self.seed["canonical_question"],
            "question": self.seed["question"],
            "target": self.seed["target"],
            "dimension": self.seed["dimension"],
            "depth_level": self.seed["depth_level"],
        }

    def round_root(self, round_number):
        path = self.controller.runtime_root / "rounds" / str(round_number)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def terminal_result(self, state):
        return {
            "next_step": state["next_step"],
            "status": state["status"],
            "business_conclusion": state["business_conclusion"],
            "state": state,
        }

    def start(self, package_version):
        if not self.controller.state_path.exists():
            manifest = build_input_manifest(self.project_root, self.config["case_id"])
            self.controller.create(
                self.config,
                manifest,
                package_version,
                sha256_file(self.project_root / self.config["answer_book_path"]),
            )
            tree = InterrogationTree()
            tree.add_node(self.seed_node())
            self.controller.update_tree(0, tree)
        else:
            state = self.controller.load_state()
            if state["package_version"] != package_version:
                raise GateError("Active package_version does not match the run's bound package_version")
            verify_input_manifest(self.project_root, read_json(self.manifest_path))
        state = self.controller.load_state()
        if state["status"] in {"COMPLETED", "EXHAUSTED", "CANCELLED"}:
            return self.terminal_result(state)
        if state["next_step"] == "AWAIT_ATTACK" and state["active_request_id"]:
            path = self.round_root(state["round"]) / "attack-request.json"
            if path.exists():
                return {"next_step": "AWAIT_ATTACK", "request": read_json(path), "state": state}
        if state["next_step"] == "AWAIT_REVIEW" and state["active_request_id"]:
            path = self.round_root(state["round"]) / "review-request.json"
            if path.exists():
                return {"next_step": "AWAIT_REVIEW", "request": read_json(path), "state": state}
        if state["next_step"] in {"SELECT_NEXT_NODE", "AWAIT_ATTACK"}:
            return self.dispatch_attack()
        if state["next_step"] == "DISPATCH_REVIEW":
            return self.dispatch_review()
        raise GateError(f"Unsupported workflow next_step: {state['next_step']}")

    def dispatch_attack(self):
        state = self.controller.dispatch(
            self.controller.load_state()["state_revision"],
            "ATTACK",
            self.seed["node_id"],
            active_role="CONTRADICTION_HUNTER",
            next_step="AWAIT_ATTACK",
        )
        if state["status"] == "EXHAUSTED":
            return self.terminal_result(state)
        round_root = self.round_root(state["round"])
        book = AnswerBook.load(self.project_root, self.config["answer_book_path"])
        manifest = read_json(self.manifest_path)
        response = book.answer(self.seed["question_id"], self.project_root, manifest)
        response_path = round_root / "answer.json"
        atomic_write_json(response_path, response)
        if len(response["assertions"]) != 1:
            raise GateError("The vertical slice requires exactly one internal answer assertion")
        trial_id = f"TRIAL-{state['active_request_id']}"
        TrialStore(self.controller.trials_path).start_trial(
            {
                "trial_id": trial_id,
                "node_id": self.seed["node_id"],
                "role": "CONTRADICTION_HUNTER",
                "attack_spec": {
                    "question_id": self.seed["question_id"],
                    "canonical_question": self.seed["canonical_question"],
                    "target": self.seed["target"],
                    "round": state["round"],
                },
            }
        )
        required_artifacts = set(response["evidence_refs"]) | {self.seed["comparison_artifact_id"]}
        artifacts = []
        for artifact in artifact_map(manifest).values():
            if artifact["artifact_id"] in required_artifacts:
                artifacts.append({**artifact, "absolute_path": str((self.project_root / artifact["path"]).resolve())})
        output_path = round_root / "attack.json"
        request = {
            "schema_version": "1.0",
            "request_path": str(round_root / "attack-request.json"),
            "request_id": state["active_request_id"],
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "node_id": self.seed["node_id"],
            "role": "CONTRADICTION_HUNTER",
            "question_id": self.seed["question_id"],
            "question": self.seed["question"],
            "target": self.seed["target"],
            "comparison_artifact_id": self.seed["comparison_artifact_id"],
            "response": response,
            "response_path": str(response_path),
            "artifacts": artifacts,
            "repair_findings": state.get("repair_findings", []),
            "output_path": str(output_path),
            "required_output": [
                "request_id", "run_id", "candidate_id", "node_id", "role", "external_assertion", "candidate",
            ],
        }
        atomic_write_json(round_root / "attack-request.json", request)
        return {"next_step": "AWAIT_ATTACK", "request": request, "state": state}

    def dispatch_review(self):
        state = self.controller.load_state()
        round_root = self.round_root(state["round"])
        candidate_path = round_root / "candidate.json"
        state = self.controller.dispatch(
            state["state_revision"],
            "REVIEW",
            self.seed["node_id"],
            active_role="REVIEWER",
            next_step="AWAIT_REVIEW",
        )
        if state["status"] == "EXHAUSTED":
            return self.terminal_result(state)
        candidate_hash = sha256_file(candidate_path)
        output_path = round_root / "review.json"
        request = {
            "schema_version": "1.0",
            "request_path": str(round_root / "review-request.json"),
            "request_id": state["active_request_id"],
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "role": "REVIEWER",
            "candidate_path": str(candidate_path),
            "candidate_hash": candidate_hash,
            "output_path": str(output_path),
            "required_output": [
                "request_id", "run_id", "candidate_id", "role", "candidate_hash", "verdict", "findings", "rationale", "evidence_refs",
            ],
        }
        atomic_write_json(round_root / "review-request.json", request)
        return {"next_step": "AWAIT_REVIEW", "request": request, "state": state}

    def submit_attack(self, artifact_path):
        state = self.controller.load_state()
        if state["next_step"] != "AWAIT_ATTACK":
            raise GateError(f"Cannot submit attack during {state['next_step']}")
        round_root = self.round_root(state["round"])
        expected_path = (round_root / "attack.json").resolve()
        if Path(artifact_path).resolve() != expected_path:
            raise GateError(f"Attack artifact must be written to {expected_path}")
        attack = read_json(expected_path)
        require_object(attack, ("external_assertion", "candidate"), "attack")
        require_identity(attack, state, "CONTRADICTION_HUNTER")
        if attack.get("node_id") != self.seed["node_id"]:
            raise GateError("Attack node_id does not match the active node")
        response = read_json(round_root / "answer.json")
        internal = response["assertions"][0]
        external = validate_assertion(attack["external_assertion"])
        manifest = read_json(self.manifest_path)
        if external["artifact_id"] != self.seed["comparison_artifact_id"]:
            raise GateError("External assertion does not reference the requested comparison artifact")
        validate_assertion_evidence(self.project_root, internal, manifest)
        validate_assertion_evidence(self.project_root, external, manifest)
        comparison = compare_numeric(internal, external)
        candidate = attack["candidate"]
        require_object(candidate, ("finding_id", "type", "severity_candidate", "evidence_refs", "summary"), "candidate finding")
        require_text(candidate, "summary")
        expected_type = "NUMERIC_CONFLICT" if comparison["verdict"] == "CONTRADICTION" else "NO_CONFLICT"
        if comparison["verdict"] == "SCOPE_MISMATCH" or candidate["type"] != expected_type:
            raise GateError(f"Candidate type must be {expected_type} after deterministic comparison")
        required_refs = {internal["artifact_id"], external["artifact_id"]}
        if not required_refs.issubset(set(candidate["evidence_refs"])):
            raise GateError("Candidate finding must cite both assertions")
        finding = validate_finding(
            {
                "finding_id": candidate["finding_id"],
                "node_id": self.seed["node_id"],
                "trial_id": f"TRIAL-{state['active_request_id']}",
                "type": candidate["type"],
                "business_status": comparison["verdict"],
                "severity_candidate": candidate["severity_candidate"],
                "evidence_refs": candidate["evidence_refs"],
                "contributor_roles": ["CONTRADICTION_HUNTER"],
                "review_status": "PENDING",
            }
        )
        candidate_record = {
            "schema_version": "1.0",
            "request_id": state["active_request_id"],
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "node_id": self.seed["node_id"],
            "package_version": state["package_version"],
            "answer_hash": response["response_hash"],
            "assertions": [internal, external],
            "comparison": comparison,
            "finding": finding,
            "summary": candidate["summary"],
        }
        candidate_path = round_root / "candidate.json"
        atomic_write_json(candidate_path, candidate_record)
        candidate_hash = sha256_file(candidate_path)

        def mutation(updated):
            updated["verified_artifacts"]["candidate"] = candidate_hash
            updated["open_findings"] = [finding]
            updated["latest_finding"] = finding
            updated["active_role"] = "controller"
            updated["next_step"] = "DISPATCH_REVIEW"
            updated.pop("repair_findings", None)

        self.controller.commit(state["state_revision"], "GATE_PASS", mutation, {"gate": "ATTACK"})
        return self.dispatch_review()

    def submit_review(self, artifact_path):
        state = self.controller.load_state()
        if state["next_step"] != "AWAIT_REVIEW":
            raise GateError(f"Cannot submit review during {state['next_step']}")
        round_root = self.round_root(state["round"])
        expected_path = (round_root / "review.json").resolve()
        if Path(artifact_path).resolve() != expected_path:
            raise GateError(f"Review artifact must be written to {expected_path}")
        review = read_json(expected_path)
        require_identity(review, state, "REVIEWER")
        candidate_path = round_root / "candidate.json"
        candidate_hash = sha256_file(candidate_path)
        if candidate_hash != state["verified_artifacts"]["candidate"]:
            raise GateError("Frozen candidate changed after review dispatch")
        if review.get("candidate_hash") != candidate_hash:
            raise GateError("Review candidate_hash does not match the frozen candidate")
        require_object(review, ("verdict", "findings", "rationale", "evidence_refs"), "review")
        if review["verdict"] not in {"ACCEPT", "REVISE"}:
            raise GateError("Review verdict must be ACCEPT or REVISE")
        require_text(review, "rationale")
        candidate = read_json(candidate_path)
        allowed_refs = set(candidate["finding"]["evidence_refs"])
        if not set(review["evidence_refs"]).issubset(allowed_refs):
            raise GateError("Review cites evidence outside the frozen candidate")
        severe = [finding for finding in review["findings"] if finding.get("severity") in {"BLOCKING", "MAJOR"}]
        if review["verdict"] == "ACCEPT" and severe:
            raise GateError("ACCEPT cannot contain open BLOCKING or MAJOR review findings")
        review_hash = sha256_file(expected_path)
        if review["verdict"] == "REVISE" or severe:
            repair_packet = {
                "request_id": state["active_request_id"],
                "candidate_hash": candidate_hash,
                "findings": review["findings"],
                "target_artifact": str(candidate_path),
            }
            atomic_write_json(round_root / "repair-packet.json", repair_packet)

            def revise_mutation(updated):
                updated["repair_findings"] = review["findings"]
                updated["active_request_id"] = None
                updated["active_role"] = "controller"
                updated["next_step"] = "AWAIT_ATTACK"

            self.controller.commit(state["state_revision"], "GATE_FAIL", revise_mutation, {"gate": "REVIEW"})
            return self.dispatch_attack()
        report_path = self.project_root / "output" / "research-report.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(self.render_report(candidate, review, review_hash), encoding="utf-8", newline="\n")
        report_hash = sha256_file(report_path)

        def accept_mutation(updated):
            updated["verified_artifacts"]["candidate"] = candidate_hash
            updated["verified_artifacts"]["review"] = review_hash
            updated["verified_artifacts"]["report"] = report_hash
            updated["review_verdict"] = "ACCEPT"
            updated["active_role"] = "controller"
            updated["next_step"] = "DELIVERY"
            updated["latest_finding"]["review_status"] = "ACCEPTED"
            updated["open_findings"] = [updated["latest_finding"]]

        self.controller.commit(state["state_revision"], "GATE_PASS", accept_mutation, {"gate": "REVIEW"})
        conclusion = "NEEDS_WORK" if candidate["finding"]["business_status"] in {"CONTRADICTION", "UNSUPPORTED"} else "READY"
        final = self.controller.complete(self.controller.load_state()["state_revision"], conclusion)
        return {
            "next_step": "DELIVERED",
            "status": final["status"],
            "business_conclusion": final["business_conclusion"],
            "report_path": str(report_path),
            "report_hash": report_hash,
            "state": final,
        }

    def render_report(self, candidate, review, review_hash):
        finding = candidate["finding"]
        comparison = candidate["comparison"]
        lines = [
            "# RedTeam DD Vertical Slice Report",
            "",
            f"- Run ID: `{candidate['run_id']}`",
            f"- Candidate ID: `{candidate['candidate_id']}`",
            f"- Finding ID: `{finding['finding_id']}`",
            f"- Business status: **{finding['business_status']}**",
            f"- Independent review: **{review['verdict']}**",
            "",
            "## Finding",
            "",
            candidate["summary"] if isinstance(candidate["summary"], str) else "Candidate summary was not provided as text.",
            "",
            "## Evidence",
            "",
            "| Source | Period | Scope | Value | Verbatim quote |",
            "| --- | --- | --- | --- | --- |",
        ]
        for assertion in candidate["assertions"]:
            lines.append(
                f"| {assertion['artifact_id']} | {assertion['period']} | {assertion['scope']} | {assertion['value']} | {assertion['verbatim_quote']} |"
            )
        lines.extend(
            [
                "",
                "## Deterministic comparison",
                "",
                f"- Type: `{finding['type']}`",
                f"- Delta: `{comparison.get('delta', 'N/A')}`",
                f"- Tolerance: `{comparison.get('tolerance', 'N/A')}`",
                "",
                "## Independent review",
                "",
                review["rationale"],
                "",
                f"- Review artifact SHA-256: `{review_hash}`",
                "",
                "Scope: one evidence-bound numeric consistency check in the vertical slice.",
                "",
            ]
        )
        return "\n".join(lines)

    def replay(self, package_version):
        if self.controller.state_path.exists():
            raise GateError("Replay requires a fresh project without .redteam/state.json")
        result = self.start(package_version)
        recorded_root = self.project_root / "replay"
        bindings = {
            "__REQUEST_ID__": result["request"]["request_id"],
            "__RUN_ID__": result["request"]["run_id"],
            "__CANDIDATE_ID__": result["request"]["candidate_id"],
        }
        attack = render_recorded(read_json(recorded_root / "attack.json"), bindings)
        attack_path = Path(result["request"]["output_path"])
        atomic_write_json(attack_path, attack)
        result = self.submit_attack(attack_path)
        if result["next_step"] != "AWAIT_REVIEW":
            return result
        bindings["__REQUEST_ID__"] = result["request"]["request_id"]
        bindings["__CANDIDATE_HASH__"] = result["request"]["candidate_hash"]
        review = render_recorded(read_json(recorded_root / "review.json"), bindings)
        review_path = Path(result["request"]["output_path"])
        atomic_write_json(review_path, review)
        return self.submit_review(review_path)
