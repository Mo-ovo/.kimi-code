import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.tree import InterrogationTree
from runtime.trials import TrialError, TrialStore


def node(node_id, parent_id=None, canonical_question="2025年合并毛利率是多少"):
    return {
        "node_id": node_id,
        "parent_id": parent_id,
        "canonical_question": canonical_question,
        "question": canonical_question + "？",
        "target": {
            "subject": "company",
            "metric": "gross_margin",
            "period": "2025",
            "scope": "consolidated",
            "unit": "ratio",
        },
        "dimension": "finance",
        "depth_level": "D1",
    }


class TreeAndTrialTests(unittest.TestCase):
    def test_duplicate_question_preserves_alias_but_schedules_only_canonical(self):
        tree = InterrogationTree()
        root = tree.add_node(node("NODE-1"))
        alias = tree.add_node(node("NODE-2", "NODE-1"))
        self.assertFalse(root["is_duplicate"])
        self.assertTrue(alias["is_duplicate"])
        self.assertEqual(alias["canonical_node_id"], "NODE-1")
        self.assertEqual(tree.canonical_count(), 1)
        self.assertEqual([item["node_id"] for item in tree.schedulable_nodes()], ["NODE-1"])
        self.assertIn("NODE-2", tree.find("NODE-1")["children"])

    def test_different_question_creates_a_new_canonical_node(self):
        tree = InterrogationTree()
        tree.add_node(node("NODE-1"))
        result = tree.add_node(node("NODE-2", "NODE-1", "2025年现金余额是多少"))
        self.assertFalse(result["is_duplicate"])
        self.assertEqual(tree.canonical_count(), 2)

    def test_trials_and_operational_attempts_are_counted_separately(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = TrialStore(Path(temporary) / "trials.jsonl")
            store.start_trial({"trial_id": "TRIAL-1", "node_id": "NODE-1", "role": "CONTRADICTION_HUNTER", "attack_spec": {"question": "毛利率？"}})
            store.start_attempt("TRIAL-1", "ATTEMPT-1", "SCHEMA_RETRY")
            store.start_trial({"trial_id": "TRIAL-2", "node_id": "NODE-1", "role": "CONTRADICTION_HUNTER", "attack_spec": {"question": "哪个数字正确？"}})
            self.assertEqual(store.summary(), {"trial_count": 2, "attempt_count": 1})
            with self.assertRaises(TrialError):
                store.start_trial({"trial_id": "TRIAL-1", "node_id": "NODE-1", "role": "CONTRADICTION_HUNTER", "attack_spec": {"question": "毛利率？"}})


if __name__ == "__main__":
    unittest.main()
