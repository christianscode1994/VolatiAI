import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from intelligence_v6.publication.transaction import (
    publish,
    scoped_lock,
    active_release,
)


class RollbackRaceTests(unittest.TestCase):

    def test_rollback_rejected_while_publisher_holds_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            candidate = root / "candidate"
            candidate.mkdir()

            for name in (
                "metadata.json",
                "source_health_report.json",
                "release_gate_v2_extended.json",
            ):
                shutil.copy2(
                    Path("data") / name,
                    candidate / name,
                )

            destination = root / "published"
            release_id = publish(candidate, destination)

            code = """
import sys
from intelligence_v6.publication.transaction import rollback
rollback(sys.argv[1], sys.argv[2])
"""

            with scoped_lock(destination):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        code,
                        str(destination),
                        release_id,
                    ],
                    capture_output=True,
                    text=True,
                )

                self.assertNotEqual(result.returncode, 0)

                self.assertIn(
                    "Publication already in progress",
                    result.stderr,
                )

            retry = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    code,
                    str(destination),
                    release_id,
                ],
                capture_output=True,
                text=True,
            )

            self.assertEqual(
                retry.returncode,
                0,
                retry.stderr,
            )

            self.assertEqual(
                active_release(destination).name,
                release_id,
            )


if __name__ == "__main__":
    unittest.main()
