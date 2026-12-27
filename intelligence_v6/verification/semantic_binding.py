"""Independent reconstruction from original semantic inputs."""

import json
from pathlib import Path

from intelligence_v6.metadata import (
    build_metadata_index,
    digest,
)
from intelligence_v6.schema import (
    validate_semantic_graph,
)


GRAPH = Path("data/graph/evidence_graph.json")
HISTORY = Path("data/graph_snapshot.json")


def verify_semantic_binding(
    graph_path=GRAPH,
    history_path=HISTORY,
    gate_path="data/release_gate_v2_extended.json",
):
    graph = json.loads(
        Path(graph_path).read_text(encoding="utf-8")
    )

    history_data = json.loads(
        Path(history_path).read_text(encoding="utf-8")
    )

    snapshots = history_data.get("snapshots", [])

    if isinstance(snapshots, dict):
        snapshots = list(snapshots.values())

    if not isinstance(snapshots, list):
        raise ValueError("Invalid historical snapshots")

    validation = validate_semantic_graph(graph)

    if not validation["valid"]:
        raise ValueError(
            f"Invalid semantic graph: {validation['errors']}"
        )

    metadata = build_metadata_index(
        graph,
        snapshots,
    )

    payload = {
        key: value
        for key, value in metadata.items()
        if key != "index_hash"
    }

    computed = digest(payload)

    if computed != metadata["index_hash"]:
        raise ValueError(
            "Semantic metadata reconstruction failed"
        )

    gate = json.loads(
        Path(gate_path).read_text(encoding="utf-8")
    )

    if gate.get("metadata_hash") != computed:
        raise ValueError(
            "Active semantic gate hash mismatch"
        )

    if gate.get("semantic", {}).get("status") != "PASS":
        raise ValueError("Semantic gate not passed")

    return {
        "verified": True,
        "index_hash": computed,
        "relationship_count": len(
            metadata["relationships"]
        ),
        "historical_snapshot_count": sum(
            item["type"] == "historical_graph_snapshot"
            for item in metadata["history"]
        ),
    }
