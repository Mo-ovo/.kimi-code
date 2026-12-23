import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.delivery import render_bindings
from runtime.package import describe_plugin, sha256_file
from runtime.parallel import OUTPUT_FILES
from runtime.store import atomic_write_json, read_json
from runtime.workflow import GateError, VerticalSliceWorkflow, render_recorded

FIXTURE = PLUGIN_ROOT / "tests" / "fixtures" / "verified-case"


class VerifiedDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "case"
        shutil.copytree(FIXTURE, self.root)
        self.package = describe_plugin(PLUGIN_ROOT)

    def tearDown(self):
        self.temporary.cleanup()

    def submit_role(self, workflow, result, role):
        request = next(item for item in result["requests"] if item["role"] == role)
        artifact = render_recorded(
            read_json(self.root / "replay" / OUTPUT_FILES[role]),
            {
                "__REQUEST_ID__": request["request_id"],
                "__BATCH_ID__": request["batch_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
            },
        )
        path = Path(request["output_path"])
        atomic_write_json(path, artifact)
        if role == "CONTRADICTION_HUNTER":
            return workflow.submit_attack(path)
        return workflow.submit_specialist(role, path)

    def to_coach(self, workflow):
        result = workflow.start(self.package)
        for role in ("EVIDENCE_AUDITOR", "ASSUMPTION_BREAKER", "CONTRADICTION_HUNTER"):
            result = self.submit_role(workflow, result, role)
        request = result["request"]
        review = render_recorded(
            read_json(self.root / "replay" / "review.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__CANDIDATE_HASH__": request["candidate_hash"],
            },
        )
        path = Path(request["output_path"])
        atomic_write_json(path, review)
        result = workflow.submit_review(path)
        self.assertEqual(result["next_step"], "AWAIT_COACH")
        return result

    def submit_recorded_coach(self, workflow, result):
        request = result["request"]
        playbook_path = Path(request["playbook_path"])
        playbook_path.parent.mkdir(parents=True, exist_ok=True)
        playbook_path.write_text((self.root / "replay" / "defense-playbook.md").read_text(encoding="utf-8"), encoding="utf-8")
        coach = render_bindings(
            read_json(self.root / "replay" / "coach-return.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__PLAYBOOK_HASH__": sha256_file(playbook_path),
            },
        )
        path = Path(request["output_path"])
        atomic_write_json(path, coach)
        result = workflow.submit_coach(path)
        self.assertEqual(result["next_step"], "AWAIT_DELIVERY_REVIEW")
        return result

    def to_approval(self, workflow):
        result = self.submit_recorded_coach(workflow, self.to_coach(workflow))
        request = result["request"]
        review = render_bindings(
            read_json(self.root / "replay" / "delivery-review.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__PACKAGE_HASH__": request["package_hash"],
                "__REPORT_HASH__": request["report_hash"],
            },
        )
        path = Path(request["output_path"])
        atomic_write_json(path, review)
        result = workflow.submit_delivery_review(path)
        self.assertEqual(result["next_step"], "AWAIT_FOUNDER_APPROVAL")
        return result

    def test_full_replay_binds_reviewed_report_and_synthetic_approval(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = workflow.replay(self.package)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["business_conclusion"], "NEEDS_WORK")
        manifest = read_json(result["manifest_path"])
        self.assertEqual(manifest["founder_approval"]["approval_type"], "SYNTHETIC_FIXTURE")
        self.assertEqual(manifest["delivery_review"]["verdict"], "ACCEPT")
        self.assertEqual(manifest["artifacts"]["redteam_report"]["sha256"], result["report_hash"])
        self.assertTrue(result["state"]["tree_frozen"])
        self.assertTrue((self.root / "output" / "defense-playbook.md").is_file())

    def test_approval_is_blocked_before_delivery_review(self):
        workflow = VerticalSliceWorkflow(self.root)
        workflow.start(self.package)
        with self.assertRaisesRegex(GateError, "not currently available"):
            workflow.approve("founder", "APPROVE")

    def test_coach_private_reference_is_blocked(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = self.to_coach(workflow)
        request = result["request"]
        playbook_path = Path(request["playbook_path"])
        playbook_path.parent.mkdir(parents=True, exist_ok=True)
        playbook_path.write_text(
            "# Defense Playbook\n\n## Evidence gaps\n\n不得引用 internal_private/test-report.md。\n\n## Response strategy\n\n无法确认。\n",
            encoding="utf-8",
        )
        coach = render_bindings(
            read_json(self.root / "replay" / "coach-return.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__PLAYBOOK_HASH__": "CONTROLLER_COMPUTES",
            },
        )
        path = Path(request["output_path"])
        atomic_write_json(path, coach)
        with self.assertRaisesRegex(GateError, "internal_private"):
            workflow.submit_coach(path)
        self.assertEqual(workflow.controller.load_state()["next_step"], "AWAIT_COACH")

    def test_changed_final_report_invalidates_delivery_review(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = self.submit_recorded_coach(workflow, self.to_coach(workflow))
        report_path = Path(result["request"]["report_path"])
        with report_path.open("a", encoding="utf-8") as handle:
            handle.write("未经授权的追加内容\n")
        request = result["request"]
        review = render_bindings(
            read_json(self.root / "replay" / "delivery-review.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__PACKAGE_HASH__": request["package_hash"],
                "__REPORT_HASH__": request["report_hash"],
            },
        )
        path = Path(request["output_path"])
        atomic_write_json(path, review)
        with self.assertRaisesRegex(GateError, "Reviewed report hash mismatch"):
            workflow.submit_delivery_review(path)

    def test_delivery_review_revise_returns_to_bounded_coach_repair(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = self.submit_recorded_coach(workflow, self.to_coach(workflow))
        request = result["request"]
        review = render_bindings(
            read_json(self.root / "replay" / "delivery-review.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__PACKAGE_HASH__": request["package_hash"],
                "__REPORT_HASH__": request["report_hash"],
            },
        )
        review["verdict"] = "REVISE"
        review["findings"] = [{"severity": "MINOR", "message": "答辩建议需要更明确地区分缺失证据"}]
        path = Path(request["output_path"])
        atomic_write_json(path, review)
        repaired = workflow.submit_delivery_review(path)
        self.assertEqual(repaired["next_step"], "AWAIT_COACH")
        self.assertEqual(len(repaired["state"]["repair_findings"]), 1)
        self.assertNotEqual(repaired["request"]["request_id"], request["request_id"])

    def test_two_verified_replays_repeat_reviewed_outputs(self):
        first = VerticalSliceWorkflow(self.root).replay(self.package)
        second_root = Path(self.temporary.name) / "second"
        shutil.copytree(FIXTURE, second_root)
        second = VerticalSliceWorkflow(second_root).replay(self.package)
        self.assertEqual(first["report_hash"], second["report_hash"])
        first_manifest = read_json(first["manifest_path"])
        second_manifest = read_json(second["manifest_path"])
        self.assertEqual(first_manifest["delivery_review"]["sha256"], second_manifest["delivery_review"]["sha256"])
        self.assertEqual(first_manifest["artifacts"], second_manifest["artifacts"])

    def test_founder_can_reject_reviewed_delivery(self):
        workflow = VerticalSliceWorkflow(self.root)
        self.to_approval(workflow)
        result = workflow.approve("founder-test", "REJECT", "Needs another review")
        self.assertEqual(result["status"], "CANCELLED")
        self.assertEqual(result["business_conclusion"], "INCONCLUSIVE")
        self.assertFalse((self.root / "output" / "delivery-manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
