import json
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.inputs import InputChangedError, InputError, build_input_manifest, verify_input_manifest
from runtime.responder import AnswerBook, AnswerBookError

from _support import copy_fixture, load_config


class InputAndResponderTests(unittest.TestCase):
    def test_manifest_and_known_answer_are_repeatable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = copy_fixture(Path(temporary) / "case")
            config = load_config(root)
            first = build_input_manifest(root, config["case_id"])
            second = build_input_manifest(root, config["case_id"])
            self.assertEqual(first, second)
            book = AnswerBook.load(root)
            response_one = book.answer("Q-GM-INTERNAL", root, first)
            response_two = book.answer("Q-GM-INTERNAL", root, first)
            self.assertEqual(response_one, response_two)
            self.assertEqual(response_one["status"], "ANSWERED")
            self.assertEqual(response_one["assertions"][0]["value"], 0.62)

    def test_missing_answer_is_explicitly_unsupported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = copy_fixture(Path(temporary) / "case")
            manifest = build_input_manifest(root, "MINI-001")
            response = AnswerBook.load(root).answer("Q-NOT-PRESENT", root, manifest)
            self.assertEqual(response["status"], "UNSUPPORTED")
            self.assertEqual(response["answer"], "无法确认")
            self.assertEqual(response["evidence_refs"], [])

    def test_raw_input_change_is_detected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = copy_fixture(Path(temporary) / "case")
            manifest = build_input_manifest(root, "MINI-001")
            with (root / "internal" / "financial-model.csv").open("a", encoding="utf-8") as handle:
                handle.write("2026,consolidated,gross_margin,0.60\n")
            with self.assertRaises(InputChangedError) as caught:
                verify_input_manifest(root, manifest)
            self.assertIn("CHANGED:internal:financial-model.csv", caught.exception.differences)

    def test_unknown_evidence_reference_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = copy_fixture(Path(temporary) / "case")
            manifest = build_input_manifest(root, "MINI-001")
            book_path = root / "answer-book.json"
            value = json.loads(book_path.read_text(encoding="utf-8"))
            value["answers"][0]["evidence_refs"] = ["internal:missing.csv"]
            book_path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(InputError, "Unknown evidence references"):
                AnswerBook.load(root).answer("Q-GM-INTERNAL", root, manifest)

    def test_answer_book_cannot_escape_project_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = copy_fixture(Path(temporary) / "case")
            with self.assertRaises(AnswerBookError):
                AnswerBook.load(root, "../answer-book.json")


if __name__ == "__main__":
    unittest.main()
