import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts"),
)

from runtime_evidence_v106 import (
    compare_baseline,
    digest,
)

class RuntimeEvidenceTests(unittest.TestCase):

    def test_missing_baseline_blocks(self):
        candidate = {"measurements": []}

        result = compare_baseline(
            candidate,
            None,
        )

        self.assertEqual(
            result["status"],
            "BLOCKED",
        )

    def test_unapproved_baseline_blocks(self):
        candidate = {"measurements": []}

        baseline = {
            "approved": False,
            "measurements": [],
        }

        result = compare_baseline(
            candidate,
            baseline,
        )

        self.assertEqual(
            result["status"],
            "BLOCKED",
        )

    def test_regression_fails(self):
        command = ["test"]

        baseline = {
            "approved": True,
            "measurements": [{
                "command": command,
                "wallSeconds": 1.0,
            }],
        }

        candidate = {
            "measurements": [{
                "command": command,
                "wallSeconds": 2.0,
            }],
        }

        result = compare_baseline(
            candidate,
            baseline,
        )

        self.assertEqual(
            result["status"],
            "FAIL",
        )

    def test_deterministic_digest(self):
        value = {"b": 2, "a": 1}

        self.assertEqual(
            digest(value),
            digest({"a": 1, "b": 2}),
        )

if __name__ == "__main__":
    unittest.main()
