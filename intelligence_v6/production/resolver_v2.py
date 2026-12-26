import json
from pathlib import Path

from intelligence_v6.schema import (
    validate_semantic_graph,
)

from intelligence_v6.metadata import (
    build_metadata_index,
)


GRAPH = Path("data/graph/evidence_graph.json")
HISTORY = Path("data/graph_snapshot.json")


def resolve(graph_path=GRAPH, history_path=HISTORY):
    graph = json.loads(
        Path(graph_path).read_text()
    )

    history_data = json.loads(
        Path(history_path).read_text()
    )

    snapshots = history_data.get("snapshots", [])

    if isinstance(snapshots, dict):
        snapshots = list(snapshots.values())

    if not isinstance(snapshots, list):
        raise ValueError("Invalid snapshot collection")

    validation = validate_semantic_graph(graph)

    metadata = build_metadata_index(
        graph,
        snapshots,
    )

    historical = [
        item for item in metadata["history"]
        if item["type"] == "historical_graph_snapshot"
    ]

    return {
        "schema": "volatiai-resolver-v2",
        "semantic_graph": validation,
        "metadata": metadata,
        "historical_snapshot_count":
            len(historical),
        "verified_relationship_count": 0,
        "semantic_publication_allowed":
            validation["valid"],
        "verified_publication_allowed": False,
        "notes": [
            "Historical snapshots are not cryptographic chains",
            "Semantic weights are not statistical probabilities",
            "No verified evidence certificates issued",
        ],
    }


def main():
    print(json.dumps(
        resolve(),
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
