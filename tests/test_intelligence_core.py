import unittest

from intelligence_core.contracts import (
    Observation,
    canonical_hash,
)

from intelligence_core.invariants import (
    validate_observations,
    acceptance,
)

from intelligence_core.contradictions import (
    compare_observations,
    ConflictType,
)

from intelligence_core.reliability import (
    ReliabilityVector,
)

from intelligence_core.temporal import (
    TemporalEdge,
    knowledge_at,
)

from intelligence_core.workflows import (
    WorkflowManifest,
)


def observation(
    identifier,
    value,
    source="source-a",
):
    return Observation(
        identifier=identifier,
        source=source,
        metric="inflation",
        value=value,
        unit="percent",
        valid_time="2026-01-01T00:00:00Z",
        observed_time="2026-01-02T00:00:00Z",
        evidence_hash="abc123",
    )


class IntelligenceCoreTests(unittest.TestCase):

    def test_canonical_hash_deterministic(self):
        self.assertEqual(
            canonical_hash({"a": 1, "b": 2}),
            canonical_hash({"b": 2, "a": 1}),
        )

    def test_observation_contract(self):
        self.assertTrue(
            observation("a", 2.5).validate()
        )

    def test_duplicate_identifier_rejected(self):
        results = validate_observations([
            observation("same", 2),
            observation("same", 3),
        ])

        self.assertFalse(
            acceptance(results)
        )

    def test_empty_evidence_rejected(self):
        self.assertFalse(
            acceptance(
                validate_observations([])
            )
        )

    def test_measurement_conflict(self):
        conflict = compare_observations(
            observation("a", 2, "source-a"),
            observation("b", 4, "source-b"),
        )

        self.assertEqual(
            conflict.category,
            ConflictType.MEASUREMENT,
        )

    def test_reliability_vector(self):
        vector = ReliabilityVector(
            1.0, 0.8, 0.9, 0.95, 1.0
        )

        self.assertTrue(
            0 <= vector.geometric_mean() <= 1
        )

    def test_future_knowledge_excluded(self):
        edge = TemporalEdge(
            "a",
            "b",
            "correlated",
            "2026-01-01T00:00:00Z",
            "2026-01-10T00:00:00Z",
            "hash",
        )

        result = knowledge_at(
            [edge],
            "2026-01-05T00:00:00Z",
        )

        self.assertEqual(result, [])

    def test_workflow_manifest(self):
        manifest = WorkflowManifest(
            "graph-build",
            "abc123",
            ("inputhash",),
            "outputhash",
        )

        self.assertEqual(
            len(manifest.identifier()),
            64,
        )


if __name__ == "__main__":
    unittest.main()
