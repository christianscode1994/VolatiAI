import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.volatiai_transaction_engine import (
    FILES,
    TransactionError,
    apply_transaction,
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TransactionFaultTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.repo = self.root / "repo"
        self.candidate = self.root / "candidate"

        for relative in FILES:
            original = self.repo / relative
            proposed = self.candidate / relative

            original.parent.mkdir(parents=True, exist_ok=True)
            proposed.parent.mkdir(parents=True, exist_ok=True)

            original.write_text(f"original:{relative}")
            proposed.write_text(f"candidate:{relative}")

        self.hashes = {
            str(p): digest(self.repo / p)
            for p in FILES
        }

        self.report = self.root / "report.json"

    def tearDown(self):
        self.tmp.cleanup()

    def precheck(self, root, candidate):
        self.assertTrue(root.is_dir())
        self.assertTrue(candidate.is_dir())

    def postcheck(self, root, candidate):
        for relative in FILES:
            self.assertEqual(
                digest(root / relative),
                digest(candidate / relative),
            )

    def verify_originals(self):
        for relative in FILES:
            self.assertEqual(
                digest(self.repo / relative),
                self.hashes[str(relative)],
            )

    def run_fault(self, stage):
        with self.assertRaises(TransactionError):
            apply_transaction(
                self.repo,
                self.candidate,
                self.precheck,
                self.postcheck,
                self.report,
                fault=stage,
            )

        self.verify_originals()

        data = json.loads(self.report.read_text())

        self.assertNotEqual(data["status"], "applied_verified")

    def test_before_first_replace(self):
        self.run_fault("before_first_replace")

    def test_after_slow_replace(self):
        self.run_fault("after_slow_replace")

    def test_after_dense_replace(self):
        self.run_fault("after_dense_replace")

    def test_after_hash_verification(self):
        self.run_fault("after_hash_verification")

    def test_during_post_validation(self):
        self.run_fault("during_post_validation")

    def test_during_rollback_verification(self):
        # Force rollback first, then inject verification failure.
        def failing_postcheck(root, candidate):
            raise TransactionError("POSTCHECK_FAILURE")

        with self.assertRaises(TransactionError):
            apply_transaction(
                self.repo,
                self.candidate,
                self.precheck,
                failing_postcheck,
                self.report,
                fault="during_rollback_verification",
            )

        self.verify_originals()

        data = json.loads(self.report.read_text())

        self.assertEqual(
            data["status"],
            "rollback_verification_failed",
        )


if __name__ == "__main__":
    unittest.main()
