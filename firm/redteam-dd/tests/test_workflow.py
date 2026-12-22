import json
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.package import describe_plugin, sha256_file
from runtime.schemas import SchemaError
from runtime.store import atomic_write_json, read_json
from runtime.workflow import GateError, VerticalSliceWorkflow, render_recorded

from _support import copy_fixture


class VerticalSliceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = copy_fixture(Path(self.temporary.name) / "case")
        self.package = describe_plugin(PLUGIN_ROOT)

    def tearDown(self):
        self.temporary.cleanup()

    def start_attack(self, workflow):
        result = workflow.start(self.package)
        bindings = {
            "__REQUEST_ID__": result["request"]["request_id"],
            "__RUN_ID__": result["request"]["run_id"],
            "__CANDIDATE_ID__": result["request"]["candidate_id"],
        }
        attack = render_recorded(read_json(self.root / "replay" / "attack.json"), bindings)
        path = Path(result["request"]["output_path"])
        atomic_write_json(path, attack)
        return result, attack, path

    def submit_attack(self, workflow):
        _, _, path = self.start_attack(workflow)
        return workflow.submit_attack(path)

    def recorded_review(self, result):
        bindings = {
            "__REQUEST_ID__": result["request"]["request_id"],
            "__RUN_ID__": result["request"]["run_id"],
            "__CANDIDATE_ID__": result["request"]["candidate_id"],
            "__CANDIDATE_HASH__": result["request"]["candidate_hash"],
        }
        return render_recorded(read_json(self.root / "replay" / "review.json"), bindings)

    def test_replay_completes_with_reviewed_numeric_conflict(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = workflow.replay(self.package)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["business_conclusion"], "NEEDS_WORK")
        report = Path(result["report_path"]).read_text(encoding="utf-8")
        self.assertIn("0.62", report)
        self.assertIn("0.68", report)
        self.assertIn("ACCEPT", report)
        state = workflow.controller.load_state()
        self.assertEqual(state["verified_artifacts"]["report"], result["report_hash"])

    def test_two_replays_produce_identical_report_hashes(self):
        first = VerticalSliceWorkflow(self.root).replay(self.package)
        second_root = copy_fixture(Path(self.temporary.name) / "second")
        second = VerticalSliceWorkflow(second_root).replay(self.package)
        self.assertEqual(first["report_hash"], second["report_hash"])

    def test_wrong_attack_request_id_is_blocked(self):
        workflow = VerticalSliceWorkflow(self.root)
        result, attack, path = self.start_attack(workflow)
        attack["request_id"] = "REQ-WRONG"
        atomic_write_json(path, attack)
        with self.assertRaisesRegex(GateError, "request_id"):
            workflow.submit_attack(path)
        self.assertEqual(workflow.controller.load_state()["state_revision"], result["state"]["state_revision"])

    def test_null_metadata_and_invalid_severity_are_rejected(self):
        workflow = VerticalSliceWorkflow(self.root)
        result, attack, path = self.start_attack(workflow)
        attack["external_assertion"]["speaker"] = None
        atomic_write_json(path, attack)
        with self.assertRaisesRegex(SchemaError, "speaker"):
            workflow.submit_attack(path)
        attack["external_assertion"]["speaker"] = "虚构公司"
        attack["candidate"]["severity_candidate"] = "HIGH"
        atomic_write_json(path, attack)
        with self.assertRaisesRegex(SchemaError, "severity_candidate"):
            workflow.submit_attack(path)
        self.assertEqual(workflow.controller.load_state()["state_revision"], result["state"]["state_revision"])

    def test_reviewer_cannot_replace_frozen_candidate(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = self.submit_attack(workflow)
        review = self.recorded_review(result)
        candidate_path = Path(result["request"]["candidate_path"])
        candidate = read_json(candidate_path)
        candidate["summary"] = "被替换的候选摘要"
        atomic_write_json(candidate_path, candidate)
        review["candidate_hash"] = sha256_file(candidate_path)
        review_path = Path(result["request"]["output_path"])
        atomic_write_json(review_path, review)
        with self.assertRaisesRegex(GateError, "Frozen candidate changed"):
            workflow.submit_review(review_path)

    def test_revise_without_remaining_attack_round_is_exhausted(self):
        config_path = self.root / "case.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["budgets"]["max_attack_rounds"] = 1
        config_path.write_text(json.dumps(config), encoding="utf-8")
        workflow = VerticalSliceWorkflow(self.root)
        result = self.submit_attack(workflow)
        review = self.recorded_review(result)
        review["verdict"] = "REVISE"
        review["findings"] = [{"severity": "MAJOR", "message": "需要进一步核对口径"}]
        review_path = Path(result["request"]["output_path"])
        atomic_write_json(review_path, review)
        exhausted = workflow.submit_review(review_path)
        self.assertEqual(exhausted["status"], "EXHAUSTED")
        self.assertEqual(exhausted["business_conclusion"], "INCONCLUSIVE")

    def test_revise_with_budget_creates_a_repair_round(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = self.submit_attack(workflow)
        review = self.recorded_review(result)
        review["verdict"] = "REVISE"
        review["findings"] = [{"severity": "MINOR", "message": "补充说明"}]
        review_path = Path(result["request"]["output_path"])
        atomic_write_json(review_path, review)
        repaired = workflow.submit_review(review_path)
        self.assertEqual(repaired["next_step"], "AWAIT_ATTACK")
        self.assertEqual(repaired["state"]["round"], 2)
        self.assertEqual(len(repaired["request"]["repair_findings"]), 1)


if __name__ == "__main__":
    unittest.main()
