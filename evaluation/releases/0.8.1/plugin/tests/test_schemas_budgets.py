import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.budgets import BudgetExhausted, consume, new_budgets, require_available, set_elapsed
from runtime.schemas import SchemaError, validate_coverage_cell

LIMITS = {
    "max_elapsed_seconds": 10,
    "max_attack_rounds": 2,
    "max_nodes": 2,
    "max_retries_per_node": 2,
    "max_review_rounds": 2,
}


class SchemaAndBudgetTests(unittest.TestCase):
    def test_coverage_can_be_complete_when_business_status_is_contradiction(self):
        cell = {
            "dimension": "finance",
            "depth": "D2",
            "coverage_status": "COVERED",
            "business_status": "CONTRADICTION",
            "evidence_level": "E2",
            "required_check_ids": ["CHECK-FINANCE"],
            "completed_check_ids": ["CHECK-FINANCE"],
            "review_status": "ACCEPTED",
        }
        self.assertEqual(validate_coverage_cell(cell)["business_status"], "CONTRADICTION")

    def test_covered_cell_requires_all_checks(self):
        cell = {
            "dimension": "finance",
            "depth": "D2",
            "coverage_status": "COVERED",
            "business_status": "PASS",
            "evidence_level": "E2",
            "required_check_ids": ["CHECK-1", "CHECK-2"],
            "completed_check_ids": ["CHECK-1"],
            "review_status": "PENDING",
        }
        with self.assertRaises(SchemaError):
            validate_coverage_cell(cell)

    def test_last_allowed_round_can_complete_but_next_round_is_blocked(self):
        budgets = new_budgets(LIMITS)
        budgets = consume(budgets, "ATTACK")
        budgets = consume(budgets, "ATTACK")
        self.assertEqual(budgets["used"]["attack_rounds"], 2)
        with self.assertRaises(BudgetExhausted) as caught:
            require_available(budgets, "ATTACK")
        self.assertEqual(caught.exception.reasons, ["MAX_ATTACK_ROUNDS"])

    def test_retry_limit_means_initial_attempt_plus_two_retries(self):
        budgets = new_budgets(LIMITS)
        budgets = consume(budgets, "RETRY", "NODE-1")
        budgets = consume(budgets, "RETRY", "NODE-1")
        self.assertEqual(budgets["used"]["retries_by_node"]["NODE-1"], 2)
        with self.assertRaises(BudgetExhausted):
            consume(budgets, "RETRY", "NODE-1")

    def test_elapsed_time_cannot_move_backwards(self):
        budgets = set_elapsed(new_budgets(LIMITS), 5)
        with self.assertRaises(ValueError):
            set_elapsed(budgets, 4)


if __name__ == "__main__":
    unittest.main()
