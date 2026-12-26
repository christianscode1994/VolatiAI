import tempfile
import unittest
from pathlib import Path

from intelligence_v6.reliability.metadata import (
    validate_metadata,
)

from intelligence_v6.reliability.publication import (
    atomic_publish,
    publication_lock,
)

from intelligence_v6.reliability.statistics import (
    bonferroni,
)

from intelligence_v6.reliability.calibration import (
    evaluate_intervals,
)

from intelligence_v6.release_gate import (
    evaluate_release,
)


class TestReliability(unittest.TestCase):

    def test_metadata_missing_fields(self):
        result = validate_metadata({})

        self.assertIn(
            "missing_snapshot_hash",
            result,
        )

    def test_bonferroni(self):
        self.assertEqual(
            bonferroni([0.01, 0.04]),
            [0.02, 0.08],
        )

    def test_interval_coverage(self):
        result = evaluate_intervals(
            [1, 2, 3],
            [0, 1, 2],
            [2, 3, 4],
        )

        self.assertEqual(
            result["empirical_coverage"],
            1.0,
        )

    def test_atomic_idempotency(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "artifact.json"

            first = atomic_publish(
                {"value": 1},
                path,
            )

            second = atomic_publish(
                {"value": 1},
                path,
            )

            self.assertEqual(
                first["status"],
                "published",
            )

            self.assertEqual(
                second["status"],
                "unchanged",
            )

    def test_scoped_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "publication.lock"

            with publication_lock(path):
                self.assertTrue(path.exists())

    def test_gate_fail_closed(self):
        result = evaluate_release()

        self.assertFalse(
            result["publication_allowed"]
        )


if __name__ == "__main__":
    unittest.main()
