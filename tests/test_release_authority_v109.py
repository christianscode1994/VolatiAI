import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts"),
)

from release_authority_v109 import (
    source_manifest,
    combine_decisions,
)

class ReleaseAuthorityTests(unittest.TestCase):

    def test_missing_evidence_blocks(self):
        result = combine_decisions(None, None)
        self.assertFalse(result["approved"])

    def test_failure_dominates(self):
        result = combine_decisions(
            {"status": "FAIL", "approved": False},
            {"status": "PASS", "approved": True},
        )
        self.assertEqual(result["status"], "FAIL")

    def test_blocked_dominates_pass(self):
        result = combine_decisions(
            {"status": "PASS", "approved": True},
            {"status": "BLOCKED", "approved": False},
        )
        self.assertEqual(result["status"], "BLOCKED")

    def test_false_approval_blocks(self):
        result = combine_decisions(
            {"status": "PASS", "approved": False},
            {"status": "PASS", "approved": True},
        )
        self.assertFalse(result["approved"])

    def test_manifest_determinism(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "scripts"
            folder.mkdir()
            (folder / "example.py").write_text("x = 1\n")

            first = source_manifest(root)
            second = source_manifest(root)

            self.assertEqual(
                first["sourceDigest"],
                second["sourceDigest"],
            )

    def test_manifest_detects_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "scripts"
            folder.mkdir()
            file = folder / "example.py"

            file.write_text("x = 1\n")
            first = source_manifest(root)

            file.write_text("x = 2\n")
            second = source_manifest(root)

            self.assertNotEqual(
                first["sourceDigest"],
                second["sourceDigest"],
            )

    def test_generated_evidence_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "scripts"
            folder.mkdir()
            (folder / "example.py").write_text("x = 1\n")

            first = source_manifest(root)

            evidence = root / ".volatiai-acceptance"
            evidence.mkdir()
            (evidence / "report.json").write_text("{}")

            second = source_manifest(root)

            self.assertEqual(
                first["sourceDigest"],
                second["sourceDigest"],
            )

if __name__ == "__main__":
    unittest.main()
