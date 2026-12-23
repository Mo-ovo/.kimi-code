import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.package import describe_plugin
from runtime.parallel import OUTPUT_FILES
from runtime.store import atomic_write_json, read_json
from runtime.trials import TrialStore
from runtime.workflow import GateError, VerticalSliceWorkflow, render_recorded

FIXTURE = PLUGIN_ROOT / "tests" / "fixtures" / "team-case"


class ParallelWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "case"
        import shutil
        shutil.copytree(FIXTURE, self.root)
        self.package = describe_plugin(PLUGIN_ROOT)

    def tearDown(self):
        self.temporary.cleanup()

    def submit_recorded(self, workflow, result, role, mutate=None):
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
        if mutate:
            mutate(artifact)
        path = Path(request["output_path"])
        atomic_write_json(path, artifact)
        if role == "CONTRADICTION_HUNTER":
            return workflow.submit_attack(path)
        return workflow.submit_specialist(role, path)

    def test_specialist_return_does_not_dispatch_review_before_full_coverage(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = workflow.start(self.package)
        self.assertEqual(len(result["requests"]), 3)
        for request in result["requests"]:
            self.assertIn("batch_id", request["required_output"])
        result = self.submit_recorded(workflow, result, "EVIDENCE_AUDITOR")
        self.assertEqual(result["next_step"], "AWAIT_SPECIALISTS")
        self.assertEqual(result["state"]["budgets"]["used"]["review_rounds"], 0)
        result = self.submit_recorded(workflow, result, "ASSUMPTION_BREAKER")
        self.assertEqual(result["state"]["budgets"]["used"]["review_rounds"], 0)
        self.assertFalse((workflow.round_root(1) / "candidate.json").exists())

    def test_duplicate_role_return_is_blocked(self):
        workflow = VerticalSliceWorkflow(self.root)
        initial = workflow.start(self.package)
        result = self.submit_recorded(workflow, initial, "EVIDENCE_AUDITOR")
        revision = result["state"]["state_revision"]
        request = next(item for item in initial["requests"] if item["role"] == "EVIDENCE_AUDITOR")
        artifact = render_recorded(
            read_json(self.root / "replay" / "evidence.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__BATCH_ID__": request["batch_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
            },
        )
        path = Path(request["output_path"])
        atomic_write_json(path, artifact)
        with self.assertRaisesRegex(GateError, "Duplicate role return"):
            workflow.submit_specialist("EVIDENCE_AUDITOR", path)
        self.assertEqual(workflow.controller.load_state()["state_revision"], revision)

    def test_team_replay_completes_with_all_supporting_results(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = workflow.replay(self.package)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["business_conclusion"], "NEEDS_WORK")
        candidate = read_json(workflow.round_root(1) / "candidate.json")
        self.assertEqual(set(candidate["supporting_results"]), {"EVIDENCE_AUDITOR", "ASSUMPTION_BREAKER"})
        self.assertEqual(TrialStore(workflow.controller.trials_path).summary()["trial_count"], 3)
        coverage = read_json(workflow.round_root(1) / "coverage.json")
        self.assertEqual(coverage["workflow_status"], "COMPLETED")
        self.assertEqual(coverage["business_conclusion"], "NEEDS_WORK")
        self.assertEqual(coverage["cells"][0]["business_status"], "CONTRADICTION")
        self.assertEqual(coverage["cells"][0]["evidence_level"], "E1")
        self.assertIn("coverage", result["state"]["verified_artifacts"])
        self.assertIn("Coverage matrix", Path(result["report_path"]).read_text(encoding="utf-8"))

    def test_accept_requires_resolution_for_real_specialist_conflict(self):
        workflow = VerticalSliceWorkflow(self.root)
        result = workflow.start(self.package)

        def unsupported(artifact):
            artifact["assessments"][0]["support_status"] = "UNSUPPORTED"

        result = self.submit_recorded(workflow, result, "EVIDENCE_AUDITOR", unsupported)
        result = self.submit_recorded(workflow, result, "ASSUMPTION_BREAKER")

        def no_conflict(artifact):
            artifact["external_assertion"]["value"] = 0.62
            artifact["candidate"]["type"] = "NO_CONFLICT"
            artifact["candidate"]["severity_candidate"] = "MINOR"
            artifact["candidate"]["summary"] = "两项毛利率一致"

        result = self.submit_recorded(workflow, result, "CONTRADICTION_HUNTER", no_conflict)
        request = result["request"]
        candidate = read_json(request["candidate_path"])
        self.assertTrue(candidate["arbitration"]["conflicts"])
        review = render_recorded(
            read_json(self.root / "replay" / "review.json"),
            {
                "__REQUEST_ID__": request["request_id"],
                "__RUN_ID__": request["run_id"],
                "__CANDIDATE_ID__": request["candidate_id"],
                "__CANDIDATE_HASH__": request["candidate_hash"],
            },
        )
        review_path = Path(request["output_path"])
        atomic_write_json(review_path, review)
        with self.assertRaisesRegex(GateError, "Unresolved arbitration conflicts"):
            workflow.submit_review(review_path)
        review["resolutions"] = [
            {
                "conflict_id": conflict["conflict_id"],
                "outcome": "UNSUPPORTED",
                "rationale": "内部主张的证据充分性不足，保留该缺口",
            }
            for conflict in candidate["arbitration"]["conflicts"]
        ]
        atomic_write_json(review_path, review)
        final = workflow.submit_review(review_path)
        self.assertEqual(final["status"], "COMPLETED")
        self.assertEqual(final["business_conclusion"], "NEEDS_WORK")

    def test_team_replay_report_hash_is_repeatable(self):
        first = VerticalSliceWorkflow(self.root).replay(self.package)
        second_root = Path(self.temporary.name) / "second"
        import shutil
        shutil.copytree(FIXTURE, second_root)
        second = VerticalSliceWorkflow(second_root).replay(self.package)
        self.assertEqual(first["report_hash"], second["report_hash"])


if __name__ == "__main__":
    unittest.main()
