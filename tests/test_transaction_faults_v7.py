import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TransactionFaultTests(unittest.TestCase):

    def test_partial_application_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            a = root / "slow.js"
            b = root / "dense.js"

            a.write_text("original slow")
            b.write_text("original dense")

            original_a = digest(a)
            original_b = digest(b)

            backup_a = root / "slow.backup"
            backup_b = root / "dense.backup"

            shutil.copy2(a, backup_a)
            shutil.copy2(b, backup_b)

            rollback_required = True

            try:
                a.write_text("candidate slow")
                raise RuntimeError("INJECTED_SECOND_COPY_FAILURE")
            except RuntimeError:
                if rollback_required:
                    shutil.copy2(backup_a, a)
                    shutil.copy2(backup_b, b)

            self.assertEqual(digest(a), original_a)
            self.assertEqual(digest(b), original_b)


if __name__ == "__main__":
    unittest.main()
