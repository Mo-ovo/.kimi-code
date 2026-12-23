import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.controller import RevisionConflict
from runtime.inputs import InputChangedError
from runtime.package import sha256_file
from runtime.store import LockTimeout, controller_lock, read_json, read_jsonl
from runtime.tree import InterrogationTree

from _support import copy_fixture, create_run


def root_node():
    return {
        "node_id": "NODE-1",
        "parent_id": None,
        "canonical_question": "2025年合并毛利率是多少",
        "question": "2025年合并毛利率是多少？",
        "target": {"subject": "company", "metric": "gross_margin", "period": "2025", "scope": "consolidated", "unit": "ratio"},
        "dimension": "finance",
        "depth_level": "D1",
    }


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = copy_fixture(Path(self.temporary.name) / "case")

    def tearDown(self):
        self.temporary.cleanup()

    def test_create_persists_state_tree_and_trace(self):
        controller, state, _ = create_run(self.root)
        self.assertEqual(state["state_revision"], 0)
        self.assertTrue(controller.tree_path.exists())
        self.assertEqual(read_json(controller.tree_path)["nodes"], [])
        events = read_jsonl(controller.trace_path)
        self.assertEqual(events[0]["event_type"], "RUN_CREATED")
        self.assertEqual(events[0]["event_sequence"], 1)

    def test_stale_revision_is_rejected_without_state_change(self):
        controller, state, _ = create_run(self.root)
        with self.assertRaises(RevisionConflict):
            controller.dispatch(1, "ATTACK")
        self.assertEqual(controller.load_state()["state_revision"], state["state_revision"])

    def test_controller_lock_blocks_concurrent_writer(self):
        controller, _, _ = create_run(self.root)
        with controller_lock(controller.lock_path):
            with self.assertRaises(LockTimeout):
                controller.dispatch(0, "ATTACK")
        self.assertEqual(controller.load_state()["state_revision"], 0)

    def test_last_allowed_round_can_complete(self):
        controller, _, _ = create_run(self.root, {"max_attack_rounds": 1})
        dispatched = controller.dispatch(0, "ATTACK")
        self.assertEqual(dispatched["budgets"]["used"]["attack_rounds"], 1)
        completed = controller.complete(1, "READY")
        self.assertEqual(completed["status"], "COMPLETED")
        self.assertEqual(completed["business_conclusion"], "READY")

    def test_required_round_beyond_cap_is_exhausted(self):
        controller, _, _ = create_run(self.root, {"max_attack_rounds": 1})
        controller.dispatch(0, "ATTACK")
        exhausted = controller.dispatch(1, "ATTACK")
        self.assertEqual(exhausted["status"], "EXHAUSTED")
        self.assertEqual(exhausted["business_conclusion"], "INCONCLUSIVE")
        self.assertEqual(exhausted["exhaustion_reasons"], ["MAX_ATTACK_ROUNDS"])
        self.assertEqual(exhausted["budgets"]["used"]["attack_rounds"], 1)
        self.assertEqual(read_jsonl(controller.trace_path)[-1]["event_type"], "BUDGET_EXHAUSTED")

    def test_elapsed_limit_is_checked_before_dispatch(self):
        controller, _, _ = create_run(self.root, {"max_elapsed_seconds": 5})
        exhausted = controller.dispatch(0, "REVIEW", elapsed_seconds=5)
        self.assertEqual(exhausted["status"], "EXHAUSTED")
        self.assertIn("MAX_ELAPSED_SECONDS", exhausted["exhaustion_reasons"])
        self.assertEqual(exhausted["budgets"]["used"]["elapsed_seconds"], 5)

    def test_interactive_pause_and_resume_preserve_next_step(self):
        controller, _, _ = create_run(self.root)
        paused = controller.pause(0, reason="AWAITING_HUMAN_INPUT", next_step="PROCESS_HUMAN_RESPONSE")
        self.assertEqual(paused["status"], "PAUSED")
        self.assertEqual(paused["next_step"], "AWAITING_HUMAN_INPUT")
        resumed = controller.resume(1)
        self.assertEqual(resumed["status"], "IN_PROGRESS")
        self.assertEqual(resumed["next_step"], "PROCESS_HUMAN_RESPONSE")

    def test_input_change_blocks_transition(self):
        controller, _, _ = create_run(self.root)
        with (self.root / "external" / "public-bp.md").open("a", encoding="utf-8") as handle:
            handle.write("追加的未验证表述。\n")
        with self.assertRaises(InputChangedError):
            controller.dispatch(0, "ATTACK")
        self.assertEqual(controller.load_state()["state_revision"], 0)

    def test_tree_update_is_hash_bound_to_state(self):
        controller, _, _ = create_run(self.root)
        tree = InterrogationTree()
        tree.add_node(root_node())
        updated = controller.update_tree(0, tree)
        self.assertEqual(updated["state_revision"], 1)
        self.assertEqual(updated["verified_artifacts"]["tree"], sha256_file(controller.tree_path))
        self.assertEqual(len(read_json(controller.tree_path)["nodes"]), 1)


if __name__ == "__main__":
    unittest.main()
