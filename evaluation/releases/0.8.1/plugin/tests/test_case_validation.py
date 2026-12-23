import json
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT))

from tools.validate_cases import sha256_file, validate_case


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def make_case(root):
    root = Path(root)
    documents = {
        "internal/bp-draft.md": "本材料为全合成虚构数据，仅用于教学与系统测试。\n内部收入为100万元。\n",
        "external/public-bp.md": "本材料为全合成虚构数据，仅用于教学与系统测试。\n发布日期：2025-12-20\n外发收入为100万元。\n",
        "interview_memos/founder.md": "本材料为全合成虚构数据，仅用于教学与系统测试。\n访谈日期：2025-12-19\n原话：收入为100万元。\n",
    }
    artifacts = []
    file_hashes = {}
    for index, (relative, content) in enumerate(documents.items(), start=1):
        path = root / "inputs" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        file_hashes[f"inputs/{relative}"] = sha256_file(path)
        domain = relative.split("/")[0]
        artifacts.append(
            {
                "artifact_id": f"ARTIFACT-{index}",
                "path": relative,
                "source_domain": domain,
                "source_type": "text",
                "evidence_level": "L2" if domain != "interview_memos" else "L1",
                "document_date": "2025-12-20" if domain == "external" else "2025-12-19" if domain == "interview_memos" else "2025-12-31",
                "information_cutoff": "2025-12-31",
                "sha256": sha256_file(path),
            }
        )
    write_json(root / "inputs" / "evidence-index.draft.json", {"schema_version": "1.0", "case_id": "TEST-001", "synthetic": True, "artifacts": artifacts})
    write_json(root / "annotations" / "case-design.json", {"case_id": "TEST-001", "case_version": "1.0.0", "canonical_facts": [], "self_check": {"unintended_issues_found": []}})
    write_json(root / "annotations" / "ground_truth.draft.json", {"case_id": "TEST-001", "case_version": "1.0.0", "defects": [], "evidence_gaps": [], "non_defects": [], "expected_business_conclusion": "READY"})
    write_json(root / "annotations" / "provenance.json", {"case_id": "TEST-001", "case_version": "1.0.0", "synthetic": True, "file_hashes": file_hashes})
    return root


class CaseValidationTests(unittest.TestCase):
    def test_valid_case_passes(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = validate_case(make_case(Path(temporary) / "case"))
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["errors"], [])

    def test_document_date_mismatch_is_detected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = make_case(Path(temporary) / "case")
            index_path = root / "inputs" / "evidence-index.draft.json"
            index = json.loads(index_path.read_text(encoding="utf-8"))
            index["artifacts"][1]["document_date"] = "2025-12-08"
            index_path.write_text(json.dumps(index), encoding="utf-8")
            result = validate_case(root)
            self.assertEqual(result["status"], "error")
            self.assertTrue(any(error.startswith("DOCUMENT_DATE_MISMATCH:ARTIFACT-2") for error in result["errors"]))

    def test_case_with_findings_cannot_expect_ready(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = make_case(Path(temporary) / "case")
            ground_truth_path = root / "annotations" / "ground_truth.draft.json"
            ground_truth = json.loads(ground_truth_path.read_text(encoding="utf-8"))
            ground_truth["evidence_gaps"] = [{"gap_id": "G001", "assertions": [], "required_evidence_refs": []}]
            ground_truth_path.write_text(json.dumps(ground_truth), encoding="utf-8")
            result = validate_case(root)
            self.assertEqual(result["status"], "error")
            self.assertTrue(any(error.startswith("EXPECTED_CONCLUSION_MISMATCH") for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()
