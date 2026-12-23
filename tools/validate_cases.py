import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = REPOSITORY_ROOT / "firm" / "redteam-dd"
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.store import atomic_write_json

REQUIRED_PATHS = (
    "annotations/case-design.json",
    "annotations/ground_truth.draft.json",
    "annotations/provenance.json",
    "inputs/evidence-index.draft.json",
)
LABEL_MARKERS = ("ground_truth", "expected_business_conclusion", "defect_id", "DRAFT_REQUIRES", "NEEDS_WORK")
DATE_PATTERNS = (r"发布日期[：:]\s*(\d{4}-\d{2}-\d{2})", r"访谈日期[：:]\s*(\d{4}-\d{2}-\d{2})")
ALLOWED_DOMAINS = {"internal", "external", "interview_memos", "internal_private"}


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path, errors):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception as error:
        errors.append(f"JSON:{path}: {error}")
        return {}


def validate_case(case_root):
    case_root = Path(case_root).resolve()
    errors = []
    warnings = []
    for relative in REQUIRED_PATHS:
        if not (case_root / relative).is_file():
            errors.append(f"MISSING_REQUIRED:{relative}")
    documents = {relative: load_json(case_root / relative, errors) for relative in REQUIRED_PATHS if (case_root / relative).is_file()}
    ground_truth = documents.get("annotations/ground_truth.draft.json", {})
    design = documents.get("annotations/case-design.json", {})
    provenance = documents.get("annotations/provenance.json", {})
    index = documents.get("inputs/evidence-index.draft.json", {})
    case_id = ground_truth.get("case_id") or case_root.name
    for label, document in (("ground_truth", ground_truth), ("case_design", design), ("provenance", provenance)):
        if document.get("case_id") != case_id:
            errors.append(f"CASE_ID_MISMATCH:{label}")
    versions = {document.get("case_version") for document in (ground_truth, design, provenance)}
    if len(versions) != 1:
        errors.append(f"CASE_VERSION_MISMATCH:{sorted(str(item) for item in versions)}")
    artifacts = index.get("artifacts", [])
    if not isinstance(artifacts, list):
        errors.append("EVIDENCE_INDEX_ARTIFACTS_NOT_ARRAY")
        artifacts = []
    artifact_by_id = {}
    for artifact in artifacts:
        artifact_id = artifact.get("artifact_id")
        if not artifact_id:
            errors.append("MISSING_ARTIFACT_ID")
            continue
        if artifact_id in artifact_by_id:
            errors.append(f"DUPLICATE_ARTIFACT_ID:{artifact_id}")
        artifact_by_id[artifact_id] = artifact
        relative = artifact.get("path", "")
        path = case_root / "inputs" / relative
        domain = artifact.get("source_domain")
        if domain not in ALLOWED_DOMAINS:
            errors.append(f"INVALID_SOURCE_DOMAIN:{artifact_id}:{domain}")
        if Path(relative).parts and Path(relative).parts[0] != domain:
            errors.append(f"DOMAIN_PATH_MISMATCH:{artifact_id}")
        if not path.is_file():
            errors.append(f"INDEX_PATH_MISSING:{artifact_id}:{relative}")
            continue
        actual_hash = sha256_file(path)
        if artifact.get("sha256") != actual_hash:
            errors.append(f"INDEX_HASH_MISMATCH:{artifact_id}")
        content = path.read_text(encoding="utf-8-sig")
        stated_dates = [match for pattern in DATE_PATTERNS for match in re.findall(pattern, content)]
        document_date = artifact.get("document_date")
        if stated_dates and document_date and document_date not in stated_dates:
            errors.append(f"DOCUMENT_DATE_MISMATCH:{artifact_id}:{document_date} not in {stated_dates}")
    for relative, expected_hash in provenance.get("file_hashes", {}).items():
        path = case_root / relative
        if not path.is_file():
            errors.append(f"PROVENANCE_PATH_MISSING:{relative}")
        elif sha256_file(path) != expected_hash:
            errors.append(f"PROVENANCE_HASH_MISMATCH:{relative}")
    findings = list(ground_truth.get("defects", [])) + list(ground_truth.get("evidence_gaps", []))
    for finding in findings:
        finding_id = finding.get("defect_id") or finding.get("gap_id") or "UNKNOWN"
        for reference in finding.get("required_evidence_refs", []):
            if reference not in artifact_by_id:
                errors.append(f"UNKNOWN_REQUIRED_EVIDENCE:{finding_id}:{reference}")
        for assertion in finding.get("assertions", []):
            relative = assertion.get("path", "")
            artifact_id = assertion.get("artifact_id")
            if artifact_id not in artifact_by_id:
                errors.append(f"UNKNOWN_ASSERTION_ARTIFACT:{finding_id}:{artifact_id}")
                continue
            if artifact_by_id[artifact_id].get("path") != relative:
                errors.append(f"ASSERTION_PATH_MISMATCH:{finding_id}:{artifact_id}")
            path = case_root / "inputs" / relative
            if not path.is_file():
                errors.append(f"ASSERTION_PATH_MISSING:{finding_id}:{relative}")
                continue
            if assertion.get("verbatim_quote") not in path.read_text(encoding="utf-8-sig"):
                errors.append(f"VERBATIM_QUOTE_MISSING:{finding_id}:{artifact_id}")
        period = finding.get("period")
        if isinstance(period, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", period):
            values = [str(assertion.get("value", "")) + assertion.get("verbatim_quote", "") for assertion in finding.get("assertions", [])]
            if not any(period in value for value in values):
                warnings.append(f"PERIOD_NOT_FOUND_IN_ASSERTIONS:{finding_id}:{period}")
    expected = ground_truth.get("expected_business_conclusion")
    if findings and expected != "NEEDS_WORK":
        errors.append(f"EXPECTED_CONCLUSION_MISMATCH:{finding_id}:{expected}")
    if not findings and expected != "READY":
        errors.append(f"EMPTY_CASE_MUST_EXPECT_READY:{expected}")
    for path in (case_root / "inputs").rglob("*"):
        if path.is_file() and path.suffix in {".md", ".csv", ".json", ".txt"}:
            content = path.read_text(encoding="utf-8-sig")
            for marker in LABEL_MARKERS:
                if marker in content:
                    errors.append(f"LABEL_LEAK:{path.relative_to(case_root)}:{marker}")
    return {
        "case_id": case_id,
        "case_version": next(iter(versions)) if len(versions) == 1 else None,
        "status": "ok" if not errors else "error",
        "defect_count": len(ground_truth.get("defects", [])),
        "evidence_gap_count": len(ground_truth.get("evidence_gaps", [])),
        "artifact_count": len(artifacts),
        "expected_business_conclusion": expected,
        "errors": errors,
        "warnings": warnings,
    }


def validate_collection(root):
    root = Path(root).resolve()
    cases = [validate_case(path) for path in sorted(root.iterdir()) if path.is_dir()]
    return {
        "schema_version": "1.0",
        "root": str(root),
        "status": "ok" if cases and all(case["status"] == "ok" for case in cases) else "error",
        "case_count": len(cases),
        "cases": cases,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate synthetic RedTeam DD cases and candidate labels")
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args(argv)
    result = validate_collection(arguments.root)
    if arguments.output:
        atomic_write_json(arguments.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
