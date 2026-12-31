import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts"),
)

from evidence_closure_v107 import (
    digest,
    check,
)

class EvidenceClosureTests(unittest.TestCase):

    def test_digest_determinism(self):
        self.assertEqual(
            digest({"a": 1, "b": 2}),
            digest({"b": 2, "a": 1}),
        )

    def test_missing_evidence_blocks(self):
        item = check(
            "missing",
            "BLOCKED",
            "No evidence",
        )

        self.assertEqual(
            item["status"],
            "BLOCKED",
        )

    def test_failure_is_not_approval(self):
        item = check(
            "failure",
            "FAIL",
            "Contradiction",
        )

        self.assertNotEqual(
            item["status"],
            "PASS",
        )

if __name__ == "__main__":
    unittest.main()
