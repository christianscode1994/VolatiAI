"""Shared, dependency-free V6 baseline identity logic."""


def baseline_identity(metadata):
    relationships = metadata.get("relationships", [])

    identifiers = sorted(
        relationship["key"]
        for relationship in relationships
    )

    if len(identifiers) != 211:
        raise ValueError(
            "Expected 211 relationship identifiers"
        )

    if len(set(identifiers)) != len(identifiers):
        raise ValueError(
            "Duplicate relationship identifiers"
        )

    hashes = sorted(metadata.get("snapshot_hashes", []))

    if len(hashes) != 7:
        raise ValueError(
            "Expected seven snapshot hashes"
        )

    return {
        "relationships": identifiers,
        "snapshot_hashes": hashes,
    }
