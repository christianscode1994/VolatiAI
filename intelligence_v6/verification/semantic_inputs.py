"""Read-only semantic metadata reconstruction."""

import json
from pathlib import Path

from intelligence_v6.metadata import (
    build_metadata_index,
)


def load_original_inputs(
    path="data/graph_snapshot.json",
):
    data = json.loads(
        Path(path).read_text(encoding="utf-8")
    )

    snapshots = data.get("snapshots")

    if isinstance(snapshots, dict):
        snapshots = list(snapshots.values())

    if not isinstance(snapshots, list):
        raise ValueError("Missing historical snapshots")

    graph = data.get("graph")

    if graph is None:
        graph = {
            "nodes": data.get("nodes", {}),
            "edges": data.get("edges", []),
        }

    return graph, snapshots


def verify_semantic_hash(
    expected_hash,
    path="data/graph_snapshot.json",
):
    graph, snapshots = load_original_inputs(path)

    metadata = build_metadata_index(
        graph,
        snapshots,
    )

    if metadata["index_hash"] != expected_hash:
        raise ValueError(
            "Independent semantic reconstruction mismatch"
        )

    return metadata
