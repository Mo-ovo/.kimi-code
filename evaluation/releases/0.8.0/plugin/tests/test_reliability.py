import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.expert import create_brief, intake_interview
from runtime.inputs import InputError
from runtime.package import describe_plugin
from runtime.recovery import quarantine_stale_artifact, reconcile
from runtime.store import atomic_write_json, read_json, read_jsonl
from runtime.workflow import VerticalSliceWorkflow

from _support import copy_fixture, create_run


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = copy_fixture(Path(self.temporary.name) / "case")

    def tearDown(self):
        self.temporary.cleanup()

    def test_interactive_pauses_then_accepts_evidence_bound_human_response(self):
        config_path = self.root / "case.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["response_mode"] = "interactive"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        workflow = VerticalSliceWorkflow(self.root)
        paused = workflow.start(describe_plugin(PLUGIN_ROOT))
        self.assertEqual(paused["next_step"], "AWAITING_HUMAN_INPUT")
        self.assertEqual(paused["state"]["status"], "PAUSED")
        self.assertEqual(paused["state"]["budgets"]["used"]["attack_rounds"], 0)
        answer = json.loads((self.root / "answer-book.json").read_text(encoding="utf-8"))["answers"][0]
        response = {
            "checkpoint_id": paused["request"]["checkpoint_id"],
            "question_id": "Q-GM-INTERNAL",
            "actor": "founder-test",
            "answer": answer["answer"],
            "evidence_refs": answer["evidence_refs"],
            "assertions": answer["assertions"],
            "submitted_at": "2026-12-23T00:00:00Z",
        }
        atomic_write_json(Path(paused["request"]["output_path"]), response)
        resumed = workflow.submit_human_response(paused["request"]["output_path"])
        self.assertEqual(resumed["next_step"], "AWAIT_ATTACK")
        self.assertEqual(resumed["state"]["budgets"]["used"]["attack_rounds"], 1)
        stored = read_json(workflow.round_root(1) / "answer.json")
        self.assertEqual(stored["responder_backend"], "founder")
        self.assertEqual(stored["response_mode"], "interactive")

    def test_invalid_human_evidence_keeps_checkpoint_paused(self):
        config_path = self.root / "case.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["response_mode"] = "interactive"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        workflow = VerticalSliceWorkflow(self.root)
        paused = workflow.start(describe_plugin(PLUGIN_ROOT))
        response = {
            "checkpoint_id": paused["request"]["checkpoint_id"],
            "question_id": "Q-GM-INTERNAL",
            "actor": "founder-test",
            "answer": "无法确认",
            "evidence_refs": ["internal:missing.csv"],
            "assertions": [],
        }
        atomic_write_json(Path(paused["request"]["output_path"]), response)
        with self.assertRaises(InputError):
            workflow.submit_human_response(paused["request"]["output_path"])
        self.assertEqual(workflow.controller.load_state()["status"], "PAUSED")

    def test_expert_brief_and_evidence_levels(self):
        brief = create_brief(self.root, "EXPERT-001", [{"question_id": "Q1", "question": "请说明测试条件", "expected_evidence_fields": ["test_conditions"]}])
        self.assertEqual(brief["status"], "BRIEF_READY")
        memo = self.root / "expert-memo.md"
        memo.write_text("全合成访谈：样品在额定负载下完成测试。", encoding="utf-8")
        pending = intake_interview(self.root, "EXPERT-001", "expert-memo.md", {
            "expert_id": "SYNTHETIC-EXPERT-1", "interview_date": "2026-12-23", "interviewer": "founder-test",
            "verification_method": "NONE", "reviewer_approved": False,
        })
        self.assertEqual(pending["evidence_level"], "E1")
        self.assertEqual(pending["status"], "PENDING_REVIEW")
        verified = intake_interview(self.root, "EXPERT-002", "expert-memo.md", {
            "expert_id": "SYNTHETIC-EXPERT-1", "interview_date": "2026-12-23", "interviewer": "founder-test",
            "verification_method": "CALLBACK", "verification_ref": "synthetic-callback-record-001",
            "reviewer_approved": True, "approved_by": "founder-test",
        })
        self.assertEqual(verified["evidence_level"], "E3")
        self.assertEqual(verified["status"], "VERIFIED")

    def test_expert_e3_requires_human_approver(self):
        memo = self.root / "expert-memo.md"
        memo.write_text("全合成访谈。", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "approved_by"):
            intake_interview(self.root, "EXPERT-003", "expert-memo.md", {
                "expert_id": "E1", "interview_date": "2026-12-23", "interviewer": "founder-test",
                "verification_method": "CALLBACK", "verification_ref": "record", "reviewer_approved": True,
            })

    def test_trace_repair_preserves_original_and_checkpoint(self):
        controller, state, _ = create_run(self.root)
        with controller.trace_path.open("a", encoding="utf-8") as handle:
            handle.write('{"event_type":"DISPATCH"')
        result = reconcile(self.root, describe_plugin(PLUGIN_ROOT))
        self.assertTrue(result["trace_repaired"])
        self.assertTrue(result["can_resume"])
        self.assertEqual(result["state_revision"], state["state_revision"])
        self.assertTrue(Path(result["trace_quarantine"]).is_file())
        self.assertEqual(read_jsonl(controller.trace_path)[-1]["event_type"], "RECOVERY")

    def test_package_mismatch_and_input_change_block_recovery(self):
        controller, _, _ = create_run(self.root)
        wrong_package = {**describe_plugin(PLUGIN_ROOT), "version": "0.0.0"}
        mismatch = reconcile(self.root, wrong_package)
        self.assertTrue(mismatch["blocked"])
        self.assertIn("ANCHOR:PACKAGE_VERSION", mismatch["buckets"]["Inconsistent"])
        with (self.root / "external" / "public-bp.md").open("a", encoding="utf-8") as handle:
            handle.write("篡改内容\n")
        changed = reconcile(self.root, describe_plugin(PLUGIN_ROOT))
        self.assertTrue(changed["blocked"])
        self.assertTrue(any(item.startswith("ANCHOR:RAW_INPUTS") for item in changed["buckets"]["Inconsistent"]))

    def test_stale_report_quarantine_does_not_consume_retry(self):
        controller, state, _ = create_run(self.root)
        stale = self.root / ".redteam" / "rounds" / "1" / "review.json"
        atomic_write_json(stale, {"request_id": "REQ-STALE", "candidate_id": "CANDIDATE-STALE"})
        result = quarantine_stale_artifact(self.root, stale, "late duplicate")
        self.assertEqual(result["status"], "QUARANTINED")
        self.assertFalse(stale.exists())
        self.assertTrue(Path(result["artifact"]).is_file())
        self.assertEqual(controller.load_state()["state_revision"], state["state_revision"])
        self.assertEqual(controller.load_state()["budgets"]["used"]["retries_by_node"], {})

    def test_terminal_state_never_auto_resumes(self):
        controller, _, _ = create_run(self.root)
        controller.complete(0, "READY")
        result = reconcile(self.root, describe_plugin(PLUGIN_ROOT))
        self.assertFalse(result["can_resume"])
        self.assertEqual(result["state_status"], "COMPLETED")

    def test_worker_status_is_explicit_running_bucket(self):
        create_run(self.root)
        result = reconcile(self.root, describe_plugin(PLUGIN_ROOT), [{"request_id": "REQ-WORKER", "status": "RUNNING"}])
        self.assertIn("REQ-WORKER", result["buckets"]["Running"])

    def test_verified_artifact_tampering_is_inconsistent(self):
        controller, _, _ = create_run(self.root)
        controller.tree_path.write_text('{"schema_version":"1.0","nodes":[]}\n', encoding="utf-8")
        result = reconcile(self.root, describe_plugin(PLUGIN_ROOT))
        self.assertTrue(result["blocked"])
        self.assertIn("tree", result["buckets"]["Inconsistent"])


if __name__ == "__main__":
    unittest.main()
