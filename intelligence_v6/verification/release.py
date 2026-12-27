"""Fail-closed statistical evidence publication gate."""

from intelligence_v6.production.verifier import (
    verify_relationship,
)
from .uncertainty import assess_claim


def evaluate(
    snapshot,
    claim,
    edge,
    trusted_keys,
    comparisons=1,
):
    verification = verify_relationship(
        snapshot,
        claim,
        edge,
        trusted_keys,
    )

    uncertainty = assess_claim(
        claim,
        comparisons=comparisons,
    )

    ready = (
        verification.get("integrity_verified") is True
        and uncertainty.get(
            "formal_robustness_verified"
        ) is True
        and verification.get(
            "publication_ready"
        ) is True
    )

    return {
        "schema": "volatiai-v6-evidence-release-v1",
        "publication_allowed": ready,
        "verification": verification,
        "uncertainty": uncertainty,
        "causality_established": False,
    }
