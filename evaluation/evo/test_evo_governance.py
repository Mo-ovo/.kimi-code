import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT / "firm" / "redteam-dd"))

from runtime.recovery import reconcile
from tools.evo import adoption_errors, rollback_release


class EvoGovernanceTests(unittest.TestCase):
    def test_independent_acceptance_supports_adoption_gate(self):
        evaluation = self._evaluation()
        review = self._review()
        self.assertEqual(adoption_errors(review, evaluation), [])

    def test_revise_or_unbound_review_blocks_adoption(self):
        evaluation = self._evaluation()
        revise = {**self._review(), "verdict": "REVISE"}
        self.assertTrue(adoption_errors(revise, evaluation))
        unbound = {**self._review(), "candidate_hash": "0" * 64}
        self.assertTrue(adoption_errors(unbound, evaluation))

    def test_archived_baseline_rolls_back_into_isolated_home(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = rollback_release("0.7.1", Path(temporary) / "home")
            self.assertEqual(result["decision"], "ROLLBACK_VERIFIED")
            self.assertEqual(result["release"], "0.7.1")

    def test_old_run_blocks_mismatched_candidate_version(self):
        evaluation = self._evaluation()
        result = reconcile(
            REPOSITORY_ROOT / "demo" / "verified-case",
            evaluation["candidate_package"],
            repair=False,
        )
        self.assertTrue(result["blocked"])
        self.assertIn("ANCHOR:PACKAGE_VERSION", result["buckets"]["Inconsistent"])

    def _evaluation(self):
        import json
        return json.loads((REPOSITORY_ROOT / "evidence" / "evo" / "candidate-evaluation.json").read_text(encoding="utf-8"))

    def _review(self):
        import json
        review = json.loads((REPOSITORY_ROOT / "evidence" / "evo" / "independent-review-v2.json").read_text(encoding="utf-8"))
        review["candidate_hash"] = self._evaluation_hash()
        return review

    def _evaluation_hash(self):
        import hashlib
        return hashlib.sha256((REPOSITORY_ROOT / "evidence" / "evo" / "candidate-evaluation.json").read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()
