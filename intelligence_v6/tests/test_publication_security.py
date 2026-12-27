import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from intelligence_v6.publication.baseline import (
    verify_baseline,
)
from intelligence_v6.publication.transaction import (
    active_release,
    publish,
    rollback,
)
from intelligence_v6.publication.security import (
    verify_release_baseline,
)


class PublicationSecurityTests(unittest.TestCase):

    def test_tampered_baseline_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "baseline.json"

            path.write_text(json.dumps({
                "git_commit": "invalid",
                "relationships": [],
                "snapshot_hashes": [],
                "baseline_sha256": "wrong",
            }))

            with self.assertRaises(ValueError):
                verify_baseline(path)

    def test_missing_git_commit_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "baseline.json"

            from intelligence_v6.publication.baseline import canonical
            import hashlib

            payload = {
                "git_commit": "0" * 40,
                "relationships": [],
                "snapshot_hashes": [],
            }

            payload["baseline_sha256"] = hashlib.sha256(
                canonical(payload)
            ).hexdigest()

            path.write_text(json.dumps(payload))

            with self.assertRaises(Exception):
                verify_baseline(path)

    def test_release_baseline_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            release = root / "release"
            release.mkdir()

            (release / "metadata.json").write_text(
                json.dumps({
                    "relationships": [
                        {"key": f"source-{i}"}
                        for i in range(211)
                    ],
                    "snapshot_hashes": [
                        f"{i:064x}" for i in range(7)
                    ],
                })
            )

            with patch(
                "intelligence_v6.publication.security.verify_baseline",
                return_value={
                    "relationships": [
                        f"trusted-{i}" for i in range(211)
                    ],
                    "snapshot_hashes": [
                        f"{i:064x}" for i in range(7)
                    ],
                },
            ):
                with self.assertRaises(ValueError):
                    verify_release_baseline(release)

    def test_publication_lock_rejects_concurrent_attempt(self):
        import subprocess
        import sys

        from intelligence_v6.publication.transaction import (
            scoped_lock,
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            with scoped_lock(root):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        (
                            "from pathlib import Path; "
                            "from intelligence_v6.publication.transaction "
                            "import scoped_lock; "
                            f"scoped_lock(Path({str(root)!r})).__enter__()"
                        ),
                    ],
                    capture_output=True,
                    text=True,
                )

                self.assertNotEqual(
                    result.returncode,
                    0,
                )


if __name__ == "__main__":
    unittest.main()
