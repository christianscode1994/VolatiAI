import unittest

from intelligence_core.adapters.signals import (
    adapt_signal,
)

from intelligence_core.adapters.graph import (
    adapt_edge,
)

from intelligence_core.adapters.sources import (
    adapt_source,
)

from intelligence_core.adapters.reliability import (
    adapt_reliability,
)

from intelligence_core.adapters.replay import (
    replay_at,
)


TIME = "2026-12-29T00:00:00Z"


class AdapterTests(unittest.TestCase):

    def test_signal_adapter(self):
        envelope = adapt_signal({
            "id": "signal-1",
            "metric": "inflation",
            "value": 2.5,
            "unit": "percent",
            "observed_at": TIME,
            "valid_at": TIME,
            "evidence_hash": "hash",
        }, "source-a")

        self.assertEqual(
            envelope.kind,
            "signal",
        )

        self.assertEqual(
            len(envelope.digest()),
            64,
        )

    def test_missing_signal_evidence(self):
        with self.assertRaises(ValueError):
            adapt_signal({
                "id": "signal-1"
            }, "source-a")

    def test_unverified_causality_rejected(self):
        with self.assertRaises(ValueError):
            adapt_edge({
                "source_node": "a",
                "target_node": "b",
                "relation": "causal",
                "valid_at": TIME,
                "observed_at": TIME,
                "evidence_hash": "hash",
            }, "graph")

    def test_source_license_rejected(self):
        with self.assertRaises(ValueError):
            adapt_source({
                "id": "source",
                "license": "UNKNOWN",
                "observed_at": TIME,
                "valid_at": TIME,
                "evidence_hash": "hash",
            })

    def test_reliability_bounds(self):
        with self.assertRaises(ValueError):
            adapt_reliability({
                "availability": 1.2,
                "freshness": 1,
                "completeness": 1,
                "consistency": 1,
                "reproducibility": 1,
            })

    def test_historical_replay(self):
        envelope = adapt_signal({
            "id": "signal-1",
            "metric": "inflation",
            "value": 2.5,
            "unit": "percent",
            "observed_at": TIME,
            "valid_at": TIME,
            "evidence_hash": "hash",
        }, "source-a")

        self.assertEqual(
            replay_at(
                [envelope],
                "2026-01-01T00:00:00Z",
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
