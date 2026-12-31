import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts"),
)

from evidence_hardening_v108 import (
    digest,
    persist_cas,
    verify_cas,
    verify_baseline,
)

class EvidenceHardeningTests(unittest.TestCase):

    def test_deterministic_digest(self):
        self.assertEqual(
            digest({"a": 1, "b": 2}),
            digest({"b": 2, "a": 1}),
        )

    def test_content_addressed_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            evidence = {"status": "BLOCKED"}

            identifier, path = persist_cas(
                evidence,
                directory,
            )

            self.assertTrue(path.exists())

            self.assertTrue(
                verify_cas(identifier, directory)
            )

    def test_tampering_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            identifier, path = persist_cas(
                {"value": 1},
                directory,
            )

            path.write_text(
                json.dumps({"value": 2})
            )

            self.assertFalse(
                verify_cas(identifier, directory)
            )

    def test_missing_baseline_blocks(self):
        result = verify_baseline(
            {"measurements": []},
            None,
        )

        self.assertEqual(
            result["status"],
            "BLOCKED",
        )

    def test_unapproved_baseline_blocks(self):
        result = verify_baseline(
            {"measurements": []},
            {
                "approved": False,
                "measurements": [],
            },
        )

        self.assertEqual(
            result["status"],
            "BLOCKED",
        )

    def test_regression_fails(self):
        baseline = {
            "approved": True,
            "measurements": [{
                "command": ["test"],
                "wallSeconds": 1.0,
            }],
        }

        candidate = {
            "measurements": [{
                "command": ["test"],
                "wallSeconds": 2.0,
                "exitCode": 0,
                "timedOut": False,
            }],
        }

        result = verify_baseline(
            candidate,
            baseline,
        )

        self.assertEqual(
            result["status"],
            "FAIL",
        )

if __name__ == "__main__":
    unittest.main()
