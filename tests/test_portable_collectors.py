import unittest

from intelligence_core.collectors.contracts import (
    CollectorContract,
)

from intelligence_core.collectors.normalize import (
    normalize,
    restore,
)

from intelligence_core.collectors.health import (
    classify_collection,
    CollectionStatus,
)

from intelligence_core.collectors.incremental import (
    should_recompute,
)

from intelligence_core.collectors.replay import (
    replay,
)


def contract():
    return CollectorContract(
        identifier="test-source",
        endpoint="https://example.com/api",
        schema_version="1",
        metric="example",
        unit="index",
        license="CC0",
        freshness_hours=24,
        retry_limit=2,
        rate_limit_per_day=100,
        worker_egress_verified=True,
    )


class PortableCollectorTests(unittest.TestCase):

    def test_contract(self):
        self.assertTrue(
            contract().validate()
        )

    def test_lossless_roundtrip(self):
        original = {
            "value": 12.5,
            "metadata": {
                "revision": 2,
                "source": "test",
            },
        }

        envelope = normalize(
            contract(),
            original,
        )

        self.assertEqual(
            restore(envelope),
            original,
        )

    def test_tampering_rejected(self):
        envelope = normalize(
            contract(),
            {"value": 1},
        )

        envelope["original"]["value"] = 2

        with self.assertRaises(ValueError):
            restore(envelope)

    def test_missing_observation(self):
        status = classify_collection(
            reachable=True,
            http_ok=True,
            schema_ok=True,
            observation_present=False,
            changed=False,
        )

        self.assertEqual(
            status,
            CollectionStatus.MISSING,
        )

    def test_unchanged_skips_recompute(self):
        result = should_recompute(
            {"value": 10},
            {"value": 10},
        )

        self.assertFalse(
            result["recompute"]
        )

    def test_changed_recomputes(self):
        result = should_recompute(
            {"value": 10},
            {"value": 11},
        )

        self.assertTrue(
            result["recompute"]
        )

    def test_replay_deterministic(self):
        records = [
            {"value": 1},
            {"value": 2},
        ]

        first = replay(
            contract(),
            records,
        )

        second = replay(
            contract(),
            records,
        )

        self.assertEqual(
            first["output_hash"],
            second["output_hash"],
        )


if __name__ == "__main__":
    unittest.main()
