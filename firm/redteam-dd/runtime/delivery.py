from datetime import datetime, timezone
from pathlib import Path

from runtime.budgets import exhaustion_reasons
from runtime.identity import GateError, require_identity
from runtime.inputs import artifact_map
from runtime.package import sha256_file
from runtime.schemas import require_object, require_text
from runtime.store import atomic_write_json, read_json


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def render_bindings(value, bindings):
    if isinstance(value, dict):
        return {key: render_bindings(item, bindings) for key, item in value.items()}
    if isinstance(value, list):
        return [render_bindings(item, bindings) for item in value]
    if isinstance(value, str):
        for key, replacement in bindings.items():
            value = value.replace(key, replacement)
        return value
    return value


class DeliveryMixin:
    def portable_path(self, path):
        return Path(path).resolve().relative_to(self.project_root).as_posix()

    def delivery_root(self):
        path = self.controller.runtime_root / "delivery"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def coach_request_result(self, request, state):
        return {"next_step": "AWAIT_COACH", "request": request, "state": state}

    def dispatch_coach(self):
        state = self.controller.load_state()
        if state["next_step"] != "AWAIT_COACH":
            raise GateError(f"Cannot dispatch Defense Coach during {state['next_step']}")
        delivery_root = self.delivery_root()
        round_root = self.round_root(state["round"])
        candidate = read_json(round_root / "candidate.json")
        coverage_path = round_root / "coverage.json"
        coverage = read_json(coverage_path) if coverage_path.exists() else None
        manifest = read_json(self.manifest_path)
        artifacts = artifact_map(manifest)
        findings = []
        allowed_refs = set()
        for finding in state.get("open_findings", []):
            public_refs = [ref for ref in finding.get("evidence_refs", []) if not ref.startswith("internal_private:")]
            allowed_refs.update(public_refs)
            findings.append(
                {
                    "finding_id": finding["finding_id"],
                    "type": finding["type"],
                    "business_status": finding["business_status"],
                    "severity_candidate": finding["severity_candidate"],
                    "fact": finding.get("fact"),
                    "dimension": finding.get("dimension"),
                    "evidence_refs": public_refs,
                }
            )
        allowed_refs.update(candidate["finding"]["evidence_refs"])
        allowed_refs = {ref for ref in allowed_refs if not ref.startswith("internal_private:")}
        evidence_index = []
        for ref in sorted(allowed_refs):
            artifact = artifacts[ref]
            evidence_index.append(
                {
                    "artifact_id": ref,
                    "source_domain": artifact["source_domain"],
                    "sha256": artifact["sha256"],
                }
            )
        projection = {
            "schema_version": "1.0",
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "tree_frozen": True,
            "findings": findings,
            "coverage_cells": coverage["cells"] if coverage else [],
            "evidence_index": evidence_index,
        }
        projection_path = delivery_root / "coach-projection.json"
        atomic_write_json(projection_path, projection)
        state = self.controller.dispatch(
            state["state_revision"],
            "DELIVERY",
            self.seed["node_id"],
            active_role="DEFENSE_COACH",
            next_step="AWAIT_COACH",
        )
        request = {
            "schema_version": "1.0",
            "request_path": str(delivery_root / "coach-request.json"),
            "request_id": state["active_request_id"],
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "role": "DEFENSE_COACH",
            "agent_type": "redteam-dd-defense-coach",
            "projection_path": str(projection_path),
            "projection_hash": sha256_file(projection_path),
            "playbook_path": str(self.project_root / "output" / "defense-playbook.md"),
            "output_path": str(delivery_root / "coach-return.json"),
            "permitted_evidence_refs": sorted(allowed_refs),
            "required_output": ["request_id", "run_id", "candidate_id", "role", "playbook_hash", "evidence_refs", "limitations"],
        }
        atomic_write_json(delivery_root / "coach-request.json", request)
        return self.coach_request_result(request, state)

    def submit_coach(self, artifact_path):
        state = self.controller.load_state()
        if state["next_step"] != "AWAIT_COACH":
            raise GateError(f"Cannot submit Defense Coach during {state['next_step']}")
        delivery_root = self.delivery_root()
        expected = (delivery_root / "coach-return.json").resolve()
        if Path(artifact_path).resolve() != expected:
            raise GateError(f"Coach return must be written to {expected}")
        result = read_json(expected)
        require_identity(result, state, "DEFENSE_COACH")
        require_object(result, ("playbook_hash", "evidence_refs", "limitations"), "coach return")
        request = read_json(delivery_root / "coach-request.json")
        if not set(result["evidence_refs"]).issubset(set(request["permitted_evidence_refs"])):
            raise GateError("Defense Coach cited evidence outside its projection")
        playbook_path = Path(request["playbook_path"])
        if not playbook_path.is_file():
            raise GateError("Defense playbook is missing")
        actual_playbook_hash = sha256_file(playbook_path)
        if result["playbook_hash"] not in {actual_playbook_hash, "CONTROLLER_COMPUTES"}:
            raise GateError("Defense playbook hash does not match coach return")
        result["playbook_hash"] = actual_playbook_hash
        atomic_write_json(expected, result)
        playbook = playbook_path.read_text(encoding="utf-8")
        for section in ("# Defense Playbook", "## Evidence gaps", "## Response strategy"):
            if section not in playbook:
                raise GateError(f"Defense playbook is missing section: {section}")
        for marker in ("internal_private/", "internal_private\\", "internal_private:"):
            if marker in playbook:
                raise GateError("Defense playbook contains an internal_private reference")
        round_root = self.round_root(state["round"])
        candidate = read_json(round_root / "candidate.json")
        review = read_json(round_root / "review.json")
        coverage_path = round_root / "coverage.json"
        coverage = read_json(coverage_path) if coverage_path.exists() else None
        report = self.render_report(candidate, review, state["verified_artifacts"]["review"], coverage)
        report += (
            "\n\n## Defense preparation\n\n"
            f"- Playbook: `output/defense-playbook.md`\n"
            f"- Playbook SHA-256: `{result['playbook_hash']}`\n"
        )
        report_path = self.project_root / "output" / "redteam-report.md"
        report_path.write_text(report, encoding="utf-8", newline="\n")
        report_hash = sha256_file(report_path)
        conclusion = coverage["business_conclusion"] if coverage else "NEEDS_WORK" if candidate["finding"]["business_status"] in {"CONTRADICTION", "UNSUPPORTED"} else "READY"
        manifest = read_json(self.manifest_path)
        artifacts = {
            "candidate": {"path": self.portable_path(round_root / "candidate.json"), "sha256": state["verified_artifacts"]["candidate"]},
            "round_review": {"path": self.portable_path(round_root / "review.json"), "sha256": state["verified_artifacts"]["review"]},
            "redteam_report": {"path": self.portable_path(report_path), "sha256": report_hash},
            "defense_playbook": {"path": self.portable_path(playbook_path), "sha256": result["playbook_hash"]},
            "input_manifest": {"path": self.portable_path(self.manifest_path), "sha256": state["verified_artifacts"]["input_manifest_file"]},
            "tree": {"path": self.portable_path(self.controller.tree_path), "sha256": state["verified_artifacts"]["tree"]},
        }
        if coverage:
            artifacts["coverage"] = {"path": self.portable_path(coverage_path), "sha256": state["verified_artifacts"]["coverage"]}
        package = {
            "schema_version": "1.0",
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "package_version": state["package_version"],
            "response_mode": state["response_mode"],
            "input_manifest_hash": state["input_manifest_hash"],
            "business_conclusion": conclusion,
            "tree_frozen": True,
            "artifacts": artifacts,
            "allowed_evidence_refs": sorted(artifact_map(manifest)),
        }
        package_path = delivery_root / "delivery-package.json"
        atomic_write_json(package_path, package)
        package_hash = sha256_file(package_path)

        def mutation(updated):
            updated["verified_artifacts"].update(
                {
                    "defense_playbook": result["playbook_hash"],
                    "redteam_report": report_hash,
                    "delivery_package": package_hash,
                    "coach_return": sha256_file(expected),
                }
            )
            updated["active_role"] = "controller"
            updated["next_step"] = "DISPATCH_DELIVERY_REVIEW"

        self.controller.commit(state["state_revision"], "GATE_PASS", mutation, {"gate": "COACH_ISOLATION"})
        return self.dispatch_delivery_review()

    def dispatch_delivery_review(self):
        state = self.controller.load_state()
        delivery_root = self.delivery_root()
        state = self.controller.dispatch(
            state["state_revision"],
            "REVIEW",
            self.seed["node_id"],
            active_role="REVIEWER",
            next_step="AWAIT_DELIVERY_REVIEW",
        )
        if state["status"] == "EXHAUSTED":
            return self.terminal_result(state)
        package_path = delivery_root / "delivery-package.json"
        request = {
            "schema_version": "1.0",
            "request_path": str(delivery_root / "delivery-review-request.json"),
            "request_id": state["active_request_id"],
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "role": "REVIEWER",
            "agent_type": "redteam-dd-reviewer",
            "review_type": "DELIVERY",
            "package_path": str(package_path),
            "package_hash": sha256_file(package_path),
            "report_path": str(self.project_root / "output" / "redteam-report.md"),
            "report_hash": state["verified_artifacts"]["redteam_report"],
            "playbook_path": str(self.project_root / "output" / "defense-playbook.md"),
            "output_path": str(delivery_root / "delivery-review.json"),
            "required_output": ["request_id", "run_id", "candidate_id", "role", "package_hash", "report_hash", "verdict", "findings", "rationale", "evidence_refs"],
        }
        atomic_write_json(delivery_root / "delivery-review-request.json", request)
        return {"next_step": "AWAIT_DELIVERY_REVIEW", "request": request, "state": state}

    def submit_delivery_review(self, artifact_path):
        state = self.controller.load_state()
        if state["next_step"] != "AWAIT_DELIVERY_REVIEW":
            raise GateError(f"Cannot submit delivery review during {state['next_step']}")
        delivery_root = self.delivery_root()
        expected = (delivery_root / "delivery-review.json").resolve()
        if Path(artifact_path).resolve() != expected:
            raise GateError(f"Delivery review must be written to {expected}")
        review = read_json(expected)
        require_identity(review, state, "REVIEWER")
        require_object(review, ("package_hash", "report_hash", "verdict", "findings", "rationale", "evidence_refs"), "delivery review")
        package_path = delivery_root / "delivery-package.json"
        package_hash = sha256_file(package_path)
        if package_hash != state["verified_artifacts"]["delivery_package"] or review["package_hash"] != package_hash:
            raise GateError("Delivery package hash mismatch")
        report_hash = sha256_file(self.project_root / "output" / "redteam-report.md")
        if report_hash != state["verified_artifacts"]["redteam_report"] or review["report_hash"] != report_hash:
            raise GateError("Reviewed report hash mismatch")
        if review["verdict"] not in {"ACCEPT", "REVISE"}:
            raise GateError("Delivery review verdict must be ACCEPT or REVISE")
        package = read_json(package_path)
        if not set(review["evidence_refs"]).issubset(set(package["allowed_evidence_refs"])):
            raise GateError("Delivery review cites evidence outside the package")
        severe = [finding for finding in review["findings"] if finding.get("severity") in {"BLOCKING", "MAJOR"}]
        if review["verdict"] == "ACCEPT" and severe:
            raise GateError("ACCEPT cannot contain open BLOCKING or MAJOR delivery findings")
        review_hash = sha256_file(expected)
        if review["verdict"] == "REVISE" or severe:
            def mutation(updated):
                updated["repair_findings"] = review["findings"]
                updated["active_request_id"] = None
                updated["active_role"] = "controller"
                updated["next_step"] = "AWAIT_COACH"

            self.controller.commit(state["state_revision"], "GATE_FAIL", mutation, {"gate": "DELIVERY_REVIEW"})
            exhausted = self.controller.load_state()
            reasons = exhaustion_reasons(exhausted["budgets"], "REVIEW")
            if reasons:
                return self.controller.exhaust(exhausted["state_revision"], reasons)
            return self.dispatch_coach()

        def mutation(updated):
            updated["verified_artifacts"]["delivery_review"] = review_hash
            updated["delivery_verdict"] = "ACCEPT"
            updated["active_role"] = "founder"
            updated["next_step"] = "AWAIT_FOUNDER_APPROVAL"

        final_state = self.controller.commit(state["state_revision"], "GATE_PASS", mutation, {"gate": "DELIVERY_REVIEW"})
        return self.approval_result(final_state)

    def approval_result(self, state):
        package = read_json(self.delivery_root() / "delivery-package.json")
        return {
            "next_step": "AWAIT_FOUNDER_APPROVAL",
            "status": state["status"],
            "business_conclusion": package["business_conclusion"],
            "report_path": str(self.project_root / "output" / "redteam-report.md"),
            "playbook_path": str(self.project_root / "output" / "defense-playbook.md"),
            "delivery_review_hash": state["verified_artifacts"]["delivery_review"],
            "state": state,
        }

    def approve(self, actor, decision, note="", synthetic=False):
        state = self.controller.load_state()
        if state["next_step"] != "AWAIT_FOUNDER_APPROVAL":
            raise GateError("Founder approval is not currently available")
        if not isinstance(actor, str) or not actor.strip():
            raise GateError("Founder approval requires a non-empty actor")
        if decision not in {"APPROVE", "REJECT"}:
            raise GateError("Founder decision must be APPROVE or REJECT")
        approval = {
            "actor": actor,
            "decision": decision,
            "note": note,
            "approval_type": "SYNTHETIC_FIXTURE" if synthetic else "HUMAN",
            "recorded_at": utc_now(),
        }
        if decision == "REJECT":
            def reject_mutation(updated):
                updated["status"] = "CANCELLED"
                updated["business_conclusion"] = "INCONCLUSIVE"
                updated["active_role"] = "controller"
                updated["next_step"] = "STOP"
                updated["founder_approval"] = approval

            final = self.controller.commit(state["state_revision"], "DECISION", reject_mutation, {"decision": "REJECT"})
            return self.terminal_result(final)
        package = read_json(self.delivery_root() / "delivery-package.json")
        review_path = self.delivery_root() / "delivery-review.json"
        manifest = {
            "schema_version": "1.0",
            "case_id": state["case_id"],
            "run_id": state["run_id"],
            "candidate_id": state["candidate_id"],
            "workflow_status": "COMPLETED",
            "business_conclusion": package["business_conclusion"],
            "input_manifest_hash": state["input_manifest_hash"],
            "package_version": state["package_version"],
            "response_mode": state["response_mode"],
            "artifacts": package["artifacts"],
            "delivery_review": {
                "path": self.portable_path(review_path),
                "sha256": state["verified_artifacts"]["delivery_review"],
                "verdict": "ACCEPT",
            },
            "founder_approval": approval,
        }
        manifest_path = self.project_root / "output" / "delivery-manifest.json"
        atomic_write_json(manifest_path, manifest)
        manifest_hash = sha256_file(manifest_path)

        def approve_mutation(updated):
            updated["verified_artifacts"]["delivery_manifest"] = manifest_hash
            updated["founder_approval"] = approval
            updated["active_role"] = "controller"
            updated["next_step"] = "DELIVERY"

        committed = self.controller.commit(state["state_revision"], "GATE_PASS", approve_mutation, {"gate": "FOUNDER_APPROVAL"})
        final = self.controller.complete(committed["state_revision"], package["business_conclusion"])
        return {
            "next_step": "DELIVERED",
            "status": final["status"],
            "business_conclusion": final["business_conclusion"],
            "report_path": str(self.project_root / "output" / "redteam-report.md"),
            "report_hash": state["verified_artifacts"]["redteam_report"],
            "manifest_path": str(manifest_path),
            "manifest_hash": manifest_hash,
            "state": final,
        }

    def replay_delivery(self, result):
        request = result["request"]
        replay_root = self.project_root / "replay"
        playbook_path = Path(request["playbook_path"])
        playbook_path.parent.mkdir(parents=True, exist_ok=True)
        playbook_path.write_text((replay_root / "defense-playbook.md").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        playbook_hash = sha256_file(playbook_path)
        coach = render_bindings(
            read_json(replay_root / "coach-return.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__PLAYBOOK_HASH__": playbook_hash,
            },
        )
        coach_path = Path(request["output_path"])
        atomic_write_json(coach_path, coach)
        result = self.submit_coach(coach_path)
        request = result["request"]
        review = render_bindings(
            read_json(replay_root / "delivery-review.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__PACKAGE_HASH__": request["package_hash"],
                "__REPORT_HASH__": request["report_hash"],
            },
        )
        review_path = Path(request["output_path"])
        atomic_write_json(review_path, review)
        result = self.submit_delivery_review(review_path)
        if result["next_step"] != "AWAIT_FOUNDER_APPROVAL":
            return result
        return self.approve(
            "synthetic-founder-fixture",
            "APPROVE",
            "Synthetic replay approval for deterministic verification only.",
            synthetic=True,
        )
