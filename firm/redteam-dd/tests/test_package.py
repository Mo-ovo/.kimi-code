import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.numeric_rules import detect_numeric_conflicts
from runtime.package import compute_package_hash, describe_plugin, file_hashes


class PackageTests(unittest.TestCase):
    def test_manifest_and_hash_are_valid(self):
        description = describe_plugin(PLUGIN_ROOT)
        self.assertEqual(description["status"], "ok")
        self.assertEqual(description["name"], "redteam-dd")
        self.assertEqual(description["version"], "0.8.1")
        self.assertEqual(description["package_hash"], compute_package_hash(file_hashes(PLUGIN_ROOT)))

    def test_hash_changes_when_package_content_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary) / "plugin"
            shutil.copytree(PLUGIN_ROOT, copied)
            before = compute_package_hash(file_hashes(copied))
            with (copied / "commands" / "start.md").open("a", encoding="utf-8") as handle:
                handle.write("\nAdditional command text.\n")
            after = compute_package_hash(file_hashes(copied))
            self.assertNotEqual(before, after)

    def test_percentage_text_conflict_is_detected(self):
        findings = detect_numeric_conflicts(PLUGIN_ROOT / "tests" / "fixtures" / "minimal-case")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["delta"], "0.06")

    def test_missing_component_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary) / "plugin"
            shutil.copytree(PLUGIN_ROOT, copied)
            manifest_path = copied / "kimi.plugin.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["commands"] = "./missing/"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not exist"):
                describe_plugin(copied)


if __name__ == "__main__":
    unittest.main()
