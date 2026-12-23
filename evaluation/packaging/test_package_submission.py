import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT))

from tools.package_submission import create_submission


class PackageSubmissionTests(unittest.TestCase):
    def make_repository(self, root):
        root.mkdir(parents=True)
        subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test Founder"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "founder@example.com"], cwd=root, check=True)
        (root / "README.md").write_text("# Synthetic package test\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-m", "docs: initial synthetic project"], cwd=root, check=True, capture_output=True)

    def test_package_contains_full_git_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            self.make_repository(root)
            result = create_submission(root, "TEST-001")
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result["git_directory_included"])
            with zipfile.ZipFile(result["zip"]) as archive:
                self.assertIn(".git/HEAD", archive.namelist())
                self.assertIn(".git/refs/heads/main", archive.namelist())
                self.assertIn("README.md", archive.namelist())

    def test_dirty_repository_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            self.make_repository(root)
            (root / "uncommitted.md").write_text("pending", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "not clean"):
                create_submission(root, "TEST-002")

    def test_forbidden_private_key_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            self.make_repository(root)
            (root / "synthetic.pem").write_text("synthetic non-secret fixture", encoding="utf-8")
            subprocess.run(["git", "add", "synthetic.pem"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-m", "test: add forbidden fixture"], cwd=root, check=True, capture_output=True)
            with self.assertRaisesRegex(RuntimeError, "FORBIDDEN_FILE"):
                create_submission(root, "TEST-003")


if __name__ == "__main__":
    unittest.main()
