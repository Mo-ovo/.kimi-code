import json
from copy import deepcopy
from pathlib import Path

from runtime.arbitration import arbitrate, audit_findings
from runtime.assumptions import validate_assumption_report
from runtime.controller import RunController
from runtime.coverage import business_conclusion as evaluate_business_conclusion
from runtime.coverage import complete_check, downgrade_evidence
from runtime.delivery import DeliveryMixin
from runtime.evidence import validate_evidence_report
from runtime.human import HumanMixin
from runtime.identity import GateError, require_identity
from runtime.inputs import artifact_map, build_input_manifest, validate_assertion_evidence, verify_input_manifest
from runtime.numeric import compare_numeric
from runtime.package import sha256_file
from runtime.parallel import OUTPUT_FILES, REQUEST_FILES, initial_batch, pending_roles, register_return, require_parallel_identity, role_request
from runtime.recovery import reconcile
from runtime.responder import AnswerBook
from runtime.schemas import require_object, require_text, validate_assertion, validate_finding
from runtime.store import atomic_write_json, read_json
from runtime.trials import TrialStore
from runtime.tree import InterrogationTree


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


class VerticalSliceWorkflow(DeliveryMixin, HumanMixin):
    def __init__(self, project_root):
        self.project_root = Path(project_root).resolve()
        self.controller = RunController(self.project_root)
        self.config = read_json(self.project_root / "case.json")
        self.seed = self.config["seed_question"]
        self.manifest_path = self.controller.input_manifest_path
        self.required_roles = self.config.get("required_roles", [])
        self.parallel_enabled = bool(self.required_roles)
        if self.parallel_enabled and set(self.required_roles) != set(OUTPUT_FILES):
            raise GateError("Parallel team runs require Contradiction Hunter, Evidence Auditor, and Assumption Breaker")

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
                sha256_file(self.project_root / self.config["answer_book_path"]) if self.config["response_mode"] == "simulated" else None,
            )
            tree = InterrogationTree()
            tree.add_node(self.seed_node())
            self.controller.update_tree(0, tree)
        else:
            recovery = reconcile(self.project_root, package_version)
            if recovery["blocked"]:
                raise GateError(f"Recovery reconciliation blocked continuation: {recovery['buckets']['Inconsistent']}")
            state = self.controller.load_state()
        state = self.controller.load_state()
        if state["status"] in {"COMPLETED", "EXHAUSTED", "CANCELLED"}:
            return self.terminal_result(state)
        if state["status"] == "PAUSED" and state["next_step"] == "AWAITING_HUMAN_INPUT":
            checkpoint = self.controller.runtime_root / "checkpoints" / state["active_checkpoint_id"] / "response-request.json"
            return {"next_step": "AWAITING_HUMAN_INPUT", "request": read_json(checkpoint), "state": state}
        if state["next_step"] == "AWAIT_COACH" and state["active_request_id"]:
            path = self.delivery_root() / "coach-request.json"
            if path.exists():
                return self.coach_request_result(read_json(path), state)
        if state["next_step"] == "AWAIT_DELIVERY_REVIEW" and state["active_request_id"]:
            path = self.delivery_root() / "delivery-review-request.json"
            if path.exists():
                return {"next_step": "AWAIT_DELIVERY_REVIEW", "request": read_json(path), "state": state}
        if state["next_step"] == "AWAIT_FOUNDER_APPROVAL":
            return self.approval_result(state)
        if state["next_step"] == "DISPATCH_DELIVERY_REVIEW":
            return self.dispatch_delivery_review()
        if state["next_step"] == "AWAIT_COACH":
            return self.dispatch_coach()
        if state["next_step"] == "AWAIT_SPECIALISTS" and state["active_request_id"]:
            return self.parallel_result()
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
        human_pause = self.pause_for_human()
        if human_pause is not None:
            return human_pause
        state = self.controller.dispatch(
            self.controller.load_state()["state_revision"],
            "ATTACK",
            self.seed["node_id"],
            active_role="ATTACK_TEAM" if self.parallel_enabled else "CONTRADICTION_HUNTER",
            next_step="AWAIT_SPECIALISTS" if self.parallel_enabled else "AWAIT_ATTACK",
        )
        if state["status"] == "EXHAUSTED":
            return self.terminal_result(state)
        if self.parallel_enabled:
            def initialize(updated):
                updated["batch"] = initial_batch(updated, self.required_roles)

            state = self.controller.commit(
                state["state_revision"], "DECISION", initialize, {"batch_id": state["active_request_id"]}
            )
        round_root = self.round_root(state["round"])
        manifest = read_json(self.manifest_path)
        if self.config["response_mode"] == "interactive":
            response = read_json(state["pending_human_response"])
            atomic_write_json(round_root / "answer.json", response)

            def clear_pending(updated):
                updated.pop("pending_human_response", None)

            state = self.controller.commit(state["state_revision"], "DECISION", clear_pending, {"response_received": True})
        else:
            book = AnswerBook.load(self.project_root, self.config["answer_book_path"])
            response = book.answer(self.seed["question_id"], self.project_root, manifest)
        response_path = round_root / "answer.json"
        if self.config["response_mode"] != "interactive":
            atomic_write_json(response_path, response)
        if len(response["assertions"]) != 1:
            raise GateError("The vertical slice requires exactly one internal answer assertion")
        seed_assertions = [validate_assertion(item) for item in self.config.get("seed_assertions", [])]
        for assertion in seed_assertions:
            validate_assertion_evidence(self.project_root, assertion, manifest)
        all_assertions = response["assertions"] + seed_assertions
        required_artifacts = set(response["evidence_refs"]) | {self.seed["comparison_artifact_id"]}
        required_artifacts.update(assertion["artifact_id"] for assertion in seed_assertions)
        artifacts = []
        for artifact in artifact_map(manifest).values():
            if artifact["artifact_id"] in required_artifacts:
                artifacts.append({**artifact, "absolute_path": str((self.project_root / artifact["path"]).resolve())})
        base_request = {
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
            "output_path": str(round_root / "attack.json"),
            "required_output": [
                "request_id", "run_id", "candidate_id", "node_id", "role", "external_assertion", "candidate",
            ],
        }
        if self.parallel_enabled:
            base_request["round_root"] = round_root
            for role, role_request_id in state["batch"]["request_ids"].items():
                TrialStore(self.controller.trials_path).start_trial(
                    {
                        "trial_id": f"TRIAL-{role_request_id}",
                        "node_id": self.seed["node_id"],
                        "role": role,
                        "attack_spec": {
                            "question_id": self.seed["question_id"],
                            "canonical_question": self.seed["canonical_question"],
                            "target": self.seed["target"],
                            "role": role,
                            "round": state["round"],
                        },
                    }
                )
            for role in self.required_roles:
                request = role_request(base_request, state, role)
                if role == "EVIDENCE_AUDITOR":
                    request["assertions"] = all_assertions
                if role == "ASSUMPTION_BREAKER":
                    request["observed_issue"] = "Compare the response assertion with the external material without answering for the company."
                atomic_write_json(Path(request["request_path"]), request)
            return self.parallel_result()
        TrialStore(self.controller.trials_path).start_trial(
            {
                "trial_id": f"TRIAL-{state['active_request_id']}",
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
        atomic_write_json(round_root / "attack-request.json", base_request)
        return {"next_step": "AWAIT_ATTACK", "request": base_request, "state": state}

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

    def build_candidate(self, state, round_root, attack):
        require_object(attack, ("external_assertion", "candidate"), "attack")
        if self.parallel_enabled:
            require_parallel_identity(attack, state, "CONTRADICTION_HUNTER")
        else:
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
                "trial_id": f"TRIAL-{attack['request_id']}",
                "type": candidate["type"],
                "business_status": comparison["verdict"],
                "severity_candidate": candidate["severity_candidate"],
                "evidence_refs": candidate["evidence_refs"],
                "contributor_roles": ["CONTRADICTION_HUNTER"],
                "review_status": "PENDING",
                "fact": {field: internal.get(field) for field in ("subject", "metric", "period", "scope", "unit")},
                "dimension": self.seed["dimension"],
            }
        )
        return {
            "schema_version": "1.0",
            "request_id": attack["request_id"],
            "batch_id": attack.get("batch_id"),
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

    def submit_attack(self, artifact_path):
        state = self.controller.load_state()
        allowed_step = "AWAIT_SPECIALISTS" if self.parallel_enabled else "AWAIT_ATTACK"
        if state["next_step"] != allowed_step:
            raise GateError(f"Cannot submit attack during {state['next_step']}")
        if self.parallel_enabled and "CONTRADICTION_HUNTER" in state["batch"]["returned_roles"]:
            raise GateError("Duplicate role return: CONTRADICTION_HUNTER")
        round_root = self.round_root(state["round"])
        expected_path = (round_root / "attack.json").resolve()
        if Path(artifact_path).resolve() != expected_path:
            raise GateError(f"Attack artifact must be written to {expected_path}")
        attack = read_json(expected_path)
        candidate_record = self.build_candidate(state, round_root, attack)
        candidate_path = round_root / "candidate.json"
        atomic_write_json(candidate_path, candidate_record)
        candidate_hash = sha256_file(candidate_path)
        finding = candidate_record["finding"]
        if self.parallel_enabled:
            batch = register_return(state["batch"], "CONTRADICTION_HUNTER")

            def parallel_mutation(updated):
                updated["batch"] = batch
                updated["verified_artifacts"]["candidate"] = candidate_hash
                updated["open_findings"] = [finding]
                updated["latest_finding"] = finding
                updated["active_role"] = "ATTACK_TEAM"
                updated["next_step"] = "AWAIT_SPECIALISTS"
                updated.pop("repair_findings", None)

            self.controller.commit(state["state_revision"], "GATE_PASS", parallel_mutation, {"gate": "ATTACK", "role": "CONTRADICTION_HUNTER"})
            return self.finish_parallel_batch()

        def mutation(updated):
            updated["verified_artifacts"]["candidate"] = candidate_hash
            updated["open_findings"] = [finding]
            updated["latest_finding"] = finding
            updated["active_role"] = "controller"
            updated["next_step"] = "DISPATCH_REVIEW"
            updated.pop("repair_findings", None)

        self.controller.commit(state["state_revision"], "GATE_PASS", mutation, {"gate": "ATTACK"})
        return self.dispatch_review()

    def parallel_result(self):
        state = self.controller.load_state()
        if not pending_roles(state["batch"]):
            return self.finish_parallel_batch()
        round_root = self.round_root(state["round"])
        requests = [read_json(round_root / REQUEST_FILES[role]) for role in pending_roles(state["batch"])]
        return {"next_step": "AWAIT_SPECIALISTS", "requests": requests, "state": state}

    def submit_specialist(self, role, artifact_path):
        if role not in {"EVIDENCE_AUDITOR", "ASSUMPTION_BREAKER"}:
            raise GateError(f"Unsupported specialist role: {role}")
        state = self.controller.load_state()
        if not self.parallel_enabled or state["next_step"] != "AWAIT_SPECIALISTS":
            raise GateError("No parallel specialist batch is awaiting this return")
        round_root = self.round_root(state["round"])
        request = read_json(round_root / REQUEST_FILES[role])
        expected_path = Path(request["output_path"]).resolve()
        if Path(artifact_path).resolve() != expected_path:
            raise GateError(f"Specialist artifact must be written to {expected_path}")
        artifact = read_json(expected_path)
        require_parallel_identity(artifact, state, role)
        role_state = {**state, "active_request_id": state["batch"]["request_ids"][role]}
        if role == "EVIDENCE_AUDITOR":
            validated = validate_evidence_report(artifact, request, role_state)
        else:
            validated = validate_assumption_report(artifact, request, role_state)
        atomic_write_json(expected_path, validated)
        artifact_hash = sha256_file(expected_path)
        batch = register_return(state["batch"], role)

        def mutation(updated):
            updated["batch"] = batch
            updated["verified_artifacts"][role.lower()] = artifact_hash
            updated["active_role"] = "ATTACK_TEAM"
            updated["next_step"] = "AWAIT_SPECIALISTS"

        self.controller.commit(state["state_revision"], "RETURN", mutation, {"role": role, "artifact_hash": artifact_hash})
        return self.finish_parallel_batch()

    def finish_parallel_batch(self):
        state = self.controller.load_state()
        if pending_roles(state["batch"]):
            return self.parallel_result()
        round_root = self.round_root(state["round"])
        candidate_path = round_root / "candidate.json"
        candidate = read_json(candidate_path)
        supporting = {}
        for role in ("EVIDENCE_AUDITOR", "ASSUMPTION_BREAKER"):
            path = round_root / OUTPUT_FILES[role]
            supporting[role] = {"sha256": sha256_file(path), "result": read_json(path)}
        candidate["supporting_results"] = supporting
        evidence_request = read_json(round_root / "evidence-request.json")
        audit_candidates = audit_findings(
            supporting["EVIDENCE_AUDITOR"]["result"],
            evidence_request["assertions"],
            self.seed["dimension"],
        )
        arbitration = arbitrate([candidate["finding"], *audit_candidates])
        candidate["arbitration"] = arbitration
        atomic_write_json(candidate_path, candidate)
        candidate_hash = sha256_file(candidate_path)

        def mutation(updated):
            updated["verified_artifacts"]["candidate"] = candidate_hash
            updated["open_findings"] = arbitration["canonical_findings"]
            updated["open_conflicts"] = arbitration["conflicts"]
            updated["active_role"] = "controller"
            updated["next_step"] = "DISPATCH_REVIEW"

        self.controller.commit(state["state_revision"], "GATE_PASS", mutation, {"gate": "TEAM_COVERAGE", "coverage": "100%"})
        return self.dispatch_review()

    def evaluate_coverage(self, state, candidate):
        configured = self.config.get("coverage_cells", [])
        if not configured:
            return None
        returned_roles = set(state["batch"]["returned_roles"])
        role_map = self.config.get("check_role_map", {})
        evidence_result = candidate["supporting_results"]["EVIDENCE_AUDITOR"]["result"]
        assessments = {item["assertion_id"]: item for item in evidence_result["assessments"]}
        priority = {"PASS": 0, "WEAK": 1, "UNSUPPORTED": 2, "CONTRADICTION": 2, "CONFLICTED": 3}
        cells = []
        for original in configured:
            cell = deepcopy(original)
            for check_id in cell["required_check_ids"]:
                role = role_map.get(check_id)
                if role in returned_roles:
                    cell = complete_check(cell, check_id, review_status="ACCEPTED")
            for assertion_id in cell.get("assertion_ids", []):
                if assertion_id in assessments:
                    cell = downgrade_evidence(
                        cell,
                        cell["evidence_level"],
                        assessments[assertion_id]["effective_level"],
                    )
            for finding in state.get("open_findings", []):
                if finding.get("dimension") == cell["dimension"]:
                    if priority[finding["business_status"]] > priority[cell["business_status"]]:
                        cell["business_status"] = finding["business_status"]
            cells.append(cell)
        result = evaluate_business_conclusion(cells)
        return {"cells": cells, **result}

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
        conflicts = candidate.get("arbitration", {}).get("conflicts", [])
        if conflicts and review["verdict"] == "ACCEPT":
            resolutions = review.get("resolutions", [])
            resolved_ids = {resolution.get("conflict_id") for resolution in resolutions}
            missing = [conflict["conflict_id"] for conflict in conflicts if conflict["conflict_id"] not in resolved_ids]
            if missing:
                raise GateError(f"Unresolved arbitration conflicts: {', '.join(missing)}")
            for resolution in resolutions:
                if resolution.get("outcome") not in {"PASS", "WEAK", "CONTRADICTION", "UNSUPPORTED"} or not resolution.get("rationale"):
                    raise GateError("Arbitration resolutions require an evidence-grounded outcome and rationale")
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
        coverage = self.evaluate_coverage(state, candidate)
        coverage_hash = None
        if coverage is not None:
            if coverage["workflow_status"] != "COMPLETED":
                atomic_write_json(round_root / "coverage-repair.json", coverage)

                def coverage_mutation(updated):
                    updated["repair_findings"] = [{"severity": "MAJOR", "message": reason} for reason in coverage["reasons"]]
                    updated["active_request_id"] = None
                    updated["active_role"] = "controller"
                    updated["next_step"] = "AWAIT_ATTACK"

                self.controller.commit(state["state_revision"], "GATE_FAIL", coverage_mutation, {"gate": "CONVERGENCE"})
                return self.dispatch_attack()
            coverage_path = round_root / "coverage.json"
            atomic_write_json(coverage_path, coverage)
            coverage_hash = sha256_file(coverage_path)
        report_path = self.project_root / "output" / "research-report.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(self.render_report(candidate, review, review_hash, coverage), encoding="utf-8", newline="\n")
        report_hash = sha256_file(report_path)

        def accept_mutation(updated):
            updated["verified_artifacts"]["candidate"] = candidate_hash
            updated["verified_artifacts"]["review"] = review_hash
            updated["verified_artifacts"]["report"] = report_hash
            if coverage_hash:
                updated["verified_artifacts"]["coverage"] = coverage_hash
            updated["review_verdict"] = "ACCEPT"
            updated["active_role"] = "controller"
            updated["next_step"] = "AWAIT_COACH" if self.config.get("verified_delivery") else "DELIVERY"
            if self.config.get("verified_delivery"):
                updated["tree_frozen"] = True
            updated["latest_finding"]["review_status"] = "ACCEPTED"
            updated["open_findings"] = [
                {**finding, "review_status": "ACCEPTED"} for finding in updated.get("open_findings", [])
            ]

        self.controller.commit(state["state_revision"], "GATE_PASS", accept_mutation, {"gate": "REVIEW"})
        if self.config.get("verified_delivery"):
            return self.dispatch_coach()
        conclusion = coverage["business_conclusion"] if coverage else "NEEDS_WORK" if candidate["finding"]["business_status"] in {"CONTRADICTION", "UNSUPPORTED"} else "READY"
        final = self.controller.complete(self.controller.load_state()["state_revision"], conclusion)
        return {
            "next_step": "DELIVERED",
            "status": final["status"],
            "business_conclusion": final["business_conclusion"],
            "report_path": str(report_path),
            "report_hash": report_hash,
            "state": final,
        }

    def render_report(self, candidate, review, review_hash, coverage=None):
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
        supporting = candidate.get("supporting_results", {})
        if supporting:
            evidence_count = len(supporting["EVIDENCE_AUDITOR"]["result"]["assessments"])
            assumption_result = supporting["ASSUMPTION_BREAKER"]["result"]
            lines.extend(
                [
                    "",
                    "## Specialist team",
                    "",
                    f"- Evidence assessments: {evidence_count}",
                    f"- Assumptions: {len(assumption_result['assumptions'])}",
                    f"- Follow-up questions: {len(assumption_result['questions'])}",
                    f"- Arbitration conflicts: {len(candidate.get('arbitration', {}).get('conflicts', []))}",
                ]
            )
        if coverage:
            lines.extend(
                [
                    "",
                    "## Coverage matrix",
                    "",
                    "| Dimension | Depth | Coverage | Business | Evidence |",
                    "| --- | --- | --- | --- | --- |",
                ]
            )
            for cell in coverage["cells"]:
                lines.append(
                    f"| {cell['dimension']} | {cell['depth']} | {cell['coverage_status']} | {cell['business_status']} | {cell['evidence_level']} |"
                )
            lines.extend(["", f"Business conclusion: **{coverage['business_conclusion']}**"])
        return "\n".join(lines)

    def replay_team(self, package_version):
        if self.controller.state_path.exists():
            raise GateError("Replay requires a fresh project without .redteam/state.json")
        result = self.start(package_version)
        recorded_root = self.project_root / "replay"
        for role in ("EVIDENCE_AUDITOR", "ASSUMPTION_BREAKER", "CONTRADICTION_HUNTER"):
            if result["next_step"] != "AWAIT_SPECIALISTS":
                raise GateError(f"Team replay expected AWAIT_SPECIALISTS before {role}")
            request = next(item for item in result["requests"] if item["role"] == role)
            bindings = {
                "__REQUEST_ID__": request["request_id"],
                "__BATCH_ID__": request["batch_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
            }
            artifact = render_recorded(read_json(recorded_root / OUTPUT_FILES[role]), bindings)
            output_path = Path(request["output_path"])
            atomic_write_json(output_path, artifact)
            if role == "CONTRADICTION_HUNTER":
                result = self.submit_attack(output_path)
            else:
                result = self.submit_specialist(role, output_path)
        if result["next_step"] != "AWAIT_REVIEW":
            return result
        request = result["request"]
        review = render_recorded(
            read_json(recorded_root / "review.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__CANDIDATE_HASH__": request["candidate_hash"],
            },
        )
        review_path = Path(request["output_path"])
        atomic_write_json(review_path, review)
        result = self.submit_review(review_path)
        if result["next_step"] == "AWAIT_COACH":
            return self.replay_delivery(result)
        return result

    def replay(self, package_version):
        if self.parallel_enabled:
            return self.replay_team(package_version)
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
        result = self.submit_review(review_path)
        if result["next_step"] == "AWAIT_COACH":
            return self.replay_delivery(result)
        return result
