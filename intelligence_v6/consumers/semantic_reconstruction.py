"""Independent semantic metadata reconstruction.

Rebuilds metadata from resolver inputs rather than trusting
the release gate's reported hash.
"""

from intelligence_v6.metadata import (
    build_metadata_index,
    digest,
)


def reconstruct(graph, snapshots):
    result = build_metadata_index(graph, snapshots)

    supplied = result["index_hash"]

    payload = {
        key: value
        for key, value in result.items()
        if key != "index_hash"
    }

    computed = digest(payload)

    if computed != supplied:
        raise ValueError(
            "Semantic metadata index hash mismatch"
        )

    return result


def verify_gate_binding(graph, snapshots, gate):
    reconstructed = reconstruct(graph, snapshots)

    expected = reconstructed["index_hash"]
    actual = gate.get("metadata_hash")

    if expected != actual:
        raise ValueError(
            "Release gate semantic hash mismatch"
        )

    return True
