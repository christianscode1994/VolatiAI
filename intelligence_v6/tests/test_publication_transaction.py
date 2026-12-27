import json
import shutil
import tempfile
import unittest
from pathlib import Path

from intelligence_v6.publication.transaction import (
    active_release,
    publish,
    rollback,
)


class TransactionTests(unittest.TestCase):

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

    def test_publish_and_read(self):
        release_id = publish(
            self.candidate,
            self.destination,
        )

        release = active_release(self.destination)

        self.assertEqual(release.name, release_id)

    def test_invalid_candidate_rejected(self):
        (self.candidate / "metadata.json").write_text("{}")

        with self.assertRaises(ValueError):
            publish(
                self.candidate,
                self.destination,
            )

        self.assertFalse(
            (self.destination / "active.json").exists()
        )

    def test_rollback(self):
        release_id = publish(
            self.candidate,
            self.destination,
        )

        rollback(
            self.destination,
            release_id,
        )

        self.assertEqual(
            active_release(self.destination).name,
            release_id,
        )

    def test_rollback_pointer_is_valid_json(self):
        release_id = publish(
            self.candidate,
            self.destination,
        )

        rollback(
            self.destination,
            release_id,
        )

        pointer = json.loads(
            (self.destination / "active.json").read_text()
        )

        self.assertEqual(
            pointer["release_id"],
            release_id,
        )

    def test_tampered_active_release_rejected(self):
        publish(
            self.candidate,
            self.destination,
        )

        release = active_release(self.destination)

        metadata = release / "metadata.json"
        metadata.write_text("{}")

        with self.assertRaises(ValueError):
            active_release(self.destination)

    def test_tampered_rollback_rejected(self):
        release_id = publish(
            self.candidate,
            self.destination,
        )

        release = (
            self.destination
            / "releases"
            / release_id
        )

        (release / "metadata.json").write_text("{}")

        with self.assertRaises(ValueError):
            rollback(
                self.destination,
                release_id,
            )


if __name__ == "__main__":
    unittest.main()
