import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))

from tools.deploy_plugin import atomic_write_json


def load_rules(path):
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location("numeric_rules_candidate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fact_matches(expected, finding):
    for field in ("subject", "metric", "period", "scope", "unit"):
        if expected.get(field) != finding.get("fact", {}).get(field):
            return False
    return True


def score_case(case_root, findings):
    case_root = Path(case_root).resolve()
    ground_truth = json.loads((case_root / "annotations" / "ground_truth.draft.json").read_text(encoding="utf-8-sig"))
    expected = [defect for defect in ground_truth.get("defects", []) if defect.get("type") == "NUMERIC_CONFLICT"]
    matched_defects = set()
    matched_findings = set()
    matches = []
    for finding in findings:
        for defect in expected:
            if defect["defect_id"] in matched_defects:
                continue
            expected_refs = {assertion["artifact_id"] for assertion in defect.get("assertions", [])}
            overlap = expected_refs & set(finding.get("evidence_refs", []))
            if fact_matches(defect, finding) and len(overlap) >= 2:
                matched_defects.add(defect["defect_id"])
                matched_findings.add(finding["finding_id"])
                matches.append({"defect_id": defect["defect_id"], "finding_id": finding["finding_id"]})
                break
    unmatched = [finding["finding_id"] for finding in findings if finding["finding_id"] not in matched_findings]
    false_positives = []
    for finding in findings:
        if finding["finding_id"] in matched_findings:
            continue
        refs = set(finding.get("evidence_refs", []))
        for negative in ground_truth.get("non_defects", []):
            negative_refs = set(negative.get("artifact_refs", []))
            if refs and refs.issubset(negative_refs):
                false_positives.append({"finding_id": finding["finding_id"], "non_defect_id": negative["non_defect_id"]})
                break
    expected_count = len(expected)
    missed = [defect["defect_id"] for defect in expected if defect["defect_id"] not in matched_defects]
    negative_count = len(ground_truth.get("non_defects", []))
    return {
        "case_id": ground_truth["case_id"],
        "expected_numeric_conflicts": expected_count,
        "matched": matches,
        "missed": missed,
        "miss_rate": len(missed) / expected_count if expected_count else 0.0,
        "unmatched_findings": unmatched,
        "non_defect_count": negative_count,
        "false_positives": false_positives,
        "false_positive_rate": len(false_positives) / negative_count if negative_count else 0.0,
        "finding_count": len(findings),
    }


def evaluate_collection(cases_root, rules_path):
    cases_root = Path(cases_root).resolve()
    rules = load_rules(rules_path)
    cases = []
    for case_root in sorted(cases_root.iterdir()):
        if not case_root.is_dir():
            continue
        findings = rules.detect_numeric_conflicts(case_root)
        cases.append(score_case(case_root, findings))
    expected = sum(case["expected_numeric_conflicts"] for case in cases)
    missed = sum(len(case["missed"]) for case in cases)
    negatives = sum(case["non_defect_count"] for case in cases)
    false_positives = sum(len(case["false_positives"]) for case in cases)
    return {
        "schema_version": "1.0",
        "scope": "NUMERIC_CONFLICT raw-material extraction",
        "rules_sha256": atomic_hash(rules_path),
        "case_count": len(cases),
        "expected_numeric_conflicts": expected,
        "detected_numeric_conflicts": expected - missed,
        "miss_rate": missed / expected if expected else 0.0,
        "false_positive_rate": false_positives / negatives if negatives else 0.0,
        "unmatched_finding_count": sum(len(case["unmatched_findings"]) for case in cases),
        "total_findings": sum(case["finding_count"] for case in cases),
        "cases": cases,
    }


def atomic_hash(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate numeric-conflict extraction on synthetic cases")
    parser.add_argument("cases", type=Path)
    parser.add_argument("--rules", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args(argv)
    result = evaluate_collection(arguments.cases, arguments.rules)
    if arguments.output:
        atomic_write_json(arguments.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
