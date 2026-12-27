import json
import tempfile
import unittest
from pathlib import Path

from intelligence_v6.publication.integrated import (
    baseline_identity,
    verify_baseline,
)


class IntegratedPublicationTests(unittest.TestCase):

    def metadata(self):
        return {
            "relationships": [
                {"key": f"source-{i:03d}"}
                for i in range(211)
            ],
            "snapshot_hashes": [
                f"{i:064x}"
                for i in range(7)
            ],
        }

    def test_baseline_identity(self):
        result = baseline_identity(self.metadata())

        self.assertEqual(
            len(result["relationships"]),
            211,
        )

        self.assertEqual(
            len(result["snapshot_hashes"]),
            7,
        )

    def test_relationship_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            baseline = root / "baseline.json"
            candidate = root / "candidate.json"

            expected = self.metadata()
            modified = self.metadata()

            modified["relationships"][0]["key"] = "tampered"

            baseline.write_text(json.dumps(expected))
            candidate.write_text(json.dumps(modified))

            with self.assertRaises(ValueError):
                verify_baseline(candidate, baseline)

    def test_snapshot_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            baseline = root / "baseline.json"
            candidate = root / "candidate.json"

            expected = self.metadata()
            modified = self.metadata()

            modified["snapshot_hashes"][0] = "f" * 64

            baseline.write_text(json.dumps(expected))
            candidate.write_text(json.dumps(modified))

            with self.assertRaises(ValueError):
                verify_baseline(candidate, baseline)


if __name__ == "__main__":
    unittest.main()
