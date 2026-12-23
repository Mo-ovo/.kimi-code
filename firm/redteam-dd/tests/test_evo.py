import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PLUGIN_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT))

from runtime.numeric_rules import detect_numeric_conflicts, extract_gross_margin_claims
from tools.evaluate_behavior import evaluate_collection

FIXTURE = PLUGIN_ROOT / "tests" / "fixtures" / "minimal-case"


class EvoBaselineTests(unittest.TestCase):
    def test_baseline_extracts_csv_but_not_percentage_text(self):
        claims = extract_gross_margin_claims(FIXTURE)
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]["source_domain"], "internal")
        self.assertEqual(detect_numeric_conflicts(FIXTURE), [])

    def test_baseline_decimal_text_can_complete_a_conflict_pair(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "case"
            shutil.copytree(FIXTURE, root)
            (root / "external" / "decimal.md").write_text(
                "本材料为全合成虚构数据。\n2025年合并毛利率为0.68。\n", encoding="utf-8"
            )
            findings = detect_numeric_conflicts(root)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0]["delta"], "0.06")

    def test_baseline_evaluation_records_real_miss(self):
        with tempfile.TemporaryDirectory() as temporary:
            cases = Path(temporary) / "cases"
            shutil.copytree(FIXTURE, cases / "MINI-001")
            result = evaluate_collection(cases, PLUGIN_ROOT / "runtime" / "numeric_rules.py")
            self.assertEqual(result["expected_numeric_conflicts"], 1)
            self.assertEqual(result["detected_numeric_conflicts"], 0)
            self.assertEqual(result["miss_rate"], 1.0)
            self.assertEqual(result["unmatched_finding_count"], 0)


if __name__ == "__main__":
    unittest.main()
