import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from intelligence_v6.publication.transaction import (
    active_release,
    publish,
)


class MultiprocessPublicationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

        self.candidate = self.root / "candidate"
        self.candidate.mkdir()

        for name in (
            "metadata.json",
            "source_health_report.json",
            "release_gate_v2_extended.json",
        ):
            shutil.copy2(
                Path("data") / name,
                self.candidate / name,
            )

        self.destination = self.root / "published"

    def tearDown(self):
        self.temp.cleanup()

    def command(self):
        return [
            sys.executable,
            "-m",
            "intelligence_v6.publication.cli",
            "publish",
            "--candidate",
            str(self.candidate),
            "--destination",
            str(self.destination),
        ]

    def test_two_publishers(self):
        first = subprocess.Popen(
            self.command(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        second = subprocess.Popen(
            self.command(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        results = [
            first.communicate(timeout=30),
            second.communicate(timeout=30),
        ]

        codes = [
            first.returncode,
            second.returncode,
        ]

        self.assertIn(0, codes)

        release = active_release(self.destination)
        self.assertTrue(release.is_dir())

    def test_crash_before_activation(self):
        environment = os.environ.copy()
        environment[
            "VOLATIAI_V6_TEST_CRASH_BEFORE_ACTIVATION"
        ] = "1"

        result = subprocess.run(
            self.command(),
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
        )

        self.assertEqual(result.returncode, 91)

        self.assertFalse(
            (self.destination / "active.json").exists()
        )

        retry = subprocess.run(
            self.command(),
            capture_output=True,
            text=True,
            timeout=30,
        )

        self.assertEqual(
            retry.returncode,
            0,
            retry.stderr,
        )

        active_release(self.destination)

    def test_abandoned_staging_recovered(self):
        staging = (
            self.destination
            / "releases"
            / ".candidate-abandoned"
        )

        staging.mkdir(parents=True)
        (staging / "partial.json").write_text("{}")

        publish(self.candidate, self.destination)

        self.assertFalse(staging.exists())


if __name__ == "__main__":
    unittest.main()
