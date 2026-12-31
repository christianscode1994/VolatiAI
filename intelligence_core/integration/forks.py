from intelligence_core.contracts import (
    canonical_hash,
)


REQUIRED_CONTRACTS = frozenset({
    "evidence_v1",
    "collector_v1",
    "graph_v1",
    "publication_v1",
})


def verify_fork(manifest):
    supported = set(
        manifest.get("contracts", [])
    )

    missing = sorted(
        REQUIRED_CONTRACTS - supported
    )

    return {
        "compatible": not missing,
        "missing": missing,
        "manifest_hash":
            canonical_hash(manifest),
    }
