import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.arbitration import arbitrate, route_issue
from runtime.assumptions import validate_assumption_report
from runtime.coverage import business_conclusion, complete_check, convergence, downgrade_evidence
from runtime.evidence import effective_level, validate_evidence_report

STATE = {"active_request_id": "REQ-TEAM-1", "run_id": "RUN-TEAM", "candidate_id": "CANDIDATE-TEAM"}


def role_request():
    return {
        "artifacts": [{"artifact_id": "internal:model.csv"}, {"artifact_id": "external:bp.md"}],
        "assertions": [{"assertion_id": "A-INT"}, {"assertion_id": "A-EXT"}],
    }


def identity(role):
    return {"request_id": "REQ-TEAM-1", "run_id": "RUN-TEAM", "candidate_id": "CANDIDATE-TEAM", "role": role}


def finding(finding_id, status, finding_type="NUMERIC_CONFLICT", refs=None):
    return {
        "finding_id": finding_id,
        "type": finding_type,
        "business_status": status,
        "evidence_refs": refs or ["internal:model.csv"],
        "contributor_roles": ["CONTRADICTION_HUNTER"],
        "trial_ids": [f"TRIAL-{finding_id}"],
        "fact": {"subject": "company", "metric": "gross_margin", "period": "2025", "scope": "consolidated", "unit": "ratio"},
    }


def cell(dimension="finance", depth="D3", evidence="E3", status="PASS"):
    return {
        "dimension": dimension,
        "depth": depth,
        "coverage_status": "UNEXPLORED",
        "business_status": status,
        "evidence_level": evidence,
        "required_check_ids": ["CHECK-1"],
        "completed_check_ids": [],
        "review_status": "PENDING",
    }


class TeamContractTests(unittest.TestCase):
    def test_evidence_auditor_covers_assertions_and_downgrades_level(self):
        report = {
            **identity("EVIDENCE_AUDITOR"),
            "assessments": [
                {"assertion_id": "A-INT", "claimed_level": "E2", "actual_level": "E2", "support_status": "SUPPORTED", "evidence_refs": ["internal:model.csv"], "rationale": "内部结构化数据"},
                {"assertion_id": "A-EXT", "claimed_level": "E3", "actual_level": "E2", "support_status": "WEAK", "evidence_refs": ["external:bp.md"], "rationale": "仅为内部口径外发"},
            ],
            "findings": [],
        }
        validated = validate_evidence_report(report, role_request(), STATE)
        self.assertEqual(validated["assessments"][1]["effective_level"], "E2")
        self.assertEqual(effective_level("E3", "E1"), "E1")

    def test_evidence_auditor_requires_full_assertion_coverage(self):
        report = {
            **identity("EVIDENCE_AUDITOR"),
            "assessments": [{"assertion_id": "A-INT", "claimed_level": "E2", "actual_level": "E2", "support_status": "SUPPORTED", "evidence_refs": ["internal:model.csv"], "rationale": "内部数据"}],
            "findings": [],
        }
        with self.assertRaisesRegex(ValueError, "every requested assertion"):
            validate_evidence_report(report, role_request(), STATE)

    def test_evidence_claimed_level_must_match_request(self):
        request = role_request()
        request["assertions"][0]["claimed_level"] = "E3"
        report = {
            **identity("EVIDENCE_AUDITOR"),
            "assessments": [
                {"assertion_id": "A-INT", "claimed_level": "E2", "actual_level": "E2", "support_status": "SUPPORTED", "evidence_refs": ["internal:model.csv"], "rationale": "内部数据"},
                {"assertion_id": "A-EXT", "claimed_level": "E2", "actual_level": "E2", "support_status": "SUPPORTED", "evidence_refs": ["external:bp.md"], "rationale": "外发原文"},
            ],
            "findings": [],
        }
        with self.assertRaisesRegex(ValueError, "claimed_level"):
            validate_evidence_report(report, request, STATE)

    def test_assumption_breaker_generates_questions_without_answers(self):
        report = {
            **identity("ASSUMPTION_BREAKER"),
            "assumptions": [{"assumption_id": "AS-1", "statement": "毛利率差异可能来自口径", "basis_refs": ["internal:model.csv"], "rationale": "需排除口径差异"}],
            "questions": [{"question_id": "Q-1", "canonical_question": "毛利率差异由哪些成本项目造成", "question": "请提供成本拆解", "target": {"subject": "company", "metric": "gross_margin", "period": "2025", "scope": "consolidated", "unit": "ratio"}, "expected_evidence_fields": ["revenue", "cogs"], "dimension": "finance", "depth_level": "D2"}],
        }
        validated = validate_assumption_report(report, role_request(), STATE)
        self.assertIn("question_fingerprint", validated["questions"][0])
        validated["questions"][0]["answer"] = "编造回答"
        with self.assertRaises(ValueError):
            validate_assumption_report(validated, role_request(), STATE)
        validated["questions"][0].pop("answer")
        validated["questions"][0]["dimension"] = "统计口径"
        validated["questions"][0]["depth_level"] = 1
        with self.assertRaisesRegex(ValueError, "dimension or depth"):
            validate_assumption_report(validated, role_request(), STATE)
        validated["questions"][0]["dimension"] = "finance"
        validated["questions"][0]["depth_level"] = "D1"
        validated["questions"][0]["target"] = "company"
        with self.assertRaisesRegex(ValueError, "question target"):
            validate_assumption_report(validated, role_request(), STATE)

    def test_arbitration_merges_duplicates_with_provenance(self):
        first = finding("F-1", "CONTRADICTION")
        second = finding("F-2", "CONTRADICTION")
        second["contributor_roles"] = ["EVIDENCE_AUDITOR"]
        result = arbitrate([first, second])
        self.assertEqual(len(result["canonical_findings"]), 1)
        self.assertEqual(result["canonical_findings"][0]["contributor_roles"], ["CONTRADICTION_HUNTER", "EVIDENCE_AUDITOR"])
        self.assertEqual(result["conflicts"], [])

    def test_arbitration_preserves_conflicts_and_related_findings(self):
        conflicted = arbitrate([finding("F-PASS", "PASS", "NO_CONFLICT"), finding("F-CONFLICT", "CONTRADICTION")])
        self.assertEqual(len(conflicted["conflicts"]), 1)
        related = arbitrate([
            finding("F-CONFLICT", "CONTRADICTION"),
            finding("F-EVIDENCE", "UNSUPPORTED", "EVIDENCE_INVALID", ["external:bp.md"]),
        ])
        self.assertEqual(len(related["canonical_findings"]), 2)
        self.assertEqual(related["conflicts"], [])
        self.assertEqual(len(related["related_groups"]), 1)
        self.assertEqual(route_issue("EVIDENCE_INVALID"), "EVIDENCE_AUDITOR")
        self.assertEqual(route_issue("UNKNOWN"), "CONFLICTED")

    def test_coverage_completion_and_conflict_block_convergence(self):
        pending = cell()
        self.assertFalse(convergence([pending])["converged"])
        covered = complete_check(pending, "CHECK-1")
        self.assertEqual(covered["coverage_status"], "COVERED")
        self.assertTrue(convergence([covered])["converged"])
        conflicted = dict(covered, business_status="CONFLICTED")
        self.assertFalse(convergence([conflicted])["converged"])

    def test_missing_e3_is_needs_work_not_exhaustion(self):
        cells = [
            complete_check(cell("technology", evidence="E2"), "CHECK-1"),
            complete_check(cell("finance", evidence="E2"), "CHECK-1"),
        ]
        result = business_conclusion(cells)
        self.assertEqual(result["workflow_status"], "COMPLETED")
        self.assertEqual(result["business_conclusion"], "NEEDS_WORK")

    def test_clean_case_with_required_e3_can_be_ready(self):
        cells = [complete_check(cell("technology"), "CHECK-1"), complete_check(cell("finance"), "CHECK-1")]
        self.assertEqual(business_conclusion(cells)["business_conclusion"], "READY")

    def test_evidence_downgrade_changes_coverage_level(self):
        covered = complete_check(cell(evidence="E3"), "CHECK-1")
        downgraded = downgrade_evidence(covered, "E3", "E1")
        self.assertEqual(downgraded["evidence_level"], "E1")


if __name__ == "__main__":
    unittest.main()
