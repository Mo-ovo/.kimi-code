import json
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
PLUGIN_ROOT = REPOSITORY_ROOT / "firm" / "redteam-dd"
sys.path.insert(0, str(REPOSITORY_ROOT))

from tools.deploy_plugin import atomic_write_json, check_deployment, install_plugin, load_registry


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.home = Path(self.temporary.name) / "kimi-home"

    def tearDown(self):
        self.temporary.cleanup()

    def test_install_and_check(self):
        installed = install_plugin(PLUGIN_ROOT, self.home)
        self.assertEqual(installed["status"], "installed")
        checked = check_deployment(PLUGIN_ROOT, self.home)
        self.assertEqual(checked["status"], "ok")
        self.assertEqual(checked["package_hash"], installed["package_hash"])
        _, registry = load_registry(self.home)
        entry = next(entry for entry in registry["plugins"] if entry["id"] == "redteam-dd")
        self.assertEqual(entry["source"], "local-path")

    def test_invalid_registry_source_is_detected(self):
        install_plugin(PLUGIN_ROOT, self.home)
        registry_path, registry = load_registry(self.home)
        entry = next(entry for entry in registry["plugins"] if entry["id"] == "redteam-dd")
        entry["source"] = "local"
        atomic_write_json(registry_path, registry)
        checked = check_deployment(PLUGIN_ROOT, self.home)
        self.assertEqual(checked["status"], "mismatch")
        self.assertIn("Plugin registry source must be local-path", checked["issues"])

    def test_drift_is_detected_and_reinstall_removes_stale_files(self):
        installed = install_plugin(PLUGIN_ROOT, self.home)
        destination = Path(installed["destination"])
        with (destination / "commands" / "start.md").open("a", encoding="utf-8") as handle:
            handle.write("\nUnexpected local edit.\n")
        stale = destination / "stale.txt"
        stale.write_text("stale", encoding="utf-8")
        self.assertEqual(check_deployment(PLUGIN_ROOT, self.home)["status"], "mismatch")
        install_plugin(PLUGIN_ROOT, self.home)
        self.assertFalse(stale.exists())
        self.assertEqual(check_deployment(PLUGIN_ROOT, self.home)["status"], "ok")

    def test_install_preserves_other_registry_entries(self):
        registry_path = self.home / "plugins" / "installed.json"
        registry_path.parent.mkdir(parents=True, exist_ok=True)
        registry_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "plugins": [
                        {
                            "id": "another-plugin",
                            "root": "D:\\example\\another-plugin",
                            "enabled": False,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        install_plugin(PLUGIN_ROOT, self.home)
        _, registry = load_registry(self.home)
        entries = {entry["id"]: entry for entry in registry["plugins"]}
        self.assertIn("another-plugin", entries)
        self.assertFalse(entries["another-plugin"]["enabled"])
        self.assertTrue(entries["redteam-dd"]["enabled"])

    def test_missing_installation_fails_check(self):
        checked = check_deployment(PLUGIN_ROOT, self.home)
        self.assertEqual(checked["status"], "mismatch")
        self.assertIn("Managed plugin directory is missing", checked["issues"])


if __name__ == "__main__":
    unittest.main()
