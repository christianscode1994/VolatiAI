"""Read-only integration with existing VolatiAI graph artifacts."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


ARTIFACTS = {
    "snapshot": "data/graph_snapshot.json",
    "backtest": "data/graph_backtest.json",
    "enriched": "data/graph_enriched.json",
    "evidence": "data/graph/evidence_graph.json",
    "digest": "data/digest_history.json",
}


def load_artifact(name):
    if name not in ARTIFACTS:
        raise ValueError(f"Unknown artifact: {name}")

    path = ROOT / ARTIFACTS[name]

    with path.open(encoding="utf-8") as f:
        return json.load(f)


def artifact_hash(name):
    obj = load_artifact(name)

    payload = json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False
    ).encode()

    return hashlib.sha256(payload).hexdigest()


def artifact_summary(name):
    obj = load_artifact(name)

    result = {
        "artifact": name,
        "sha256": artifact_hash(name),
        "top_level_type": type(obj).__name__,
    }

    if isinstance(obj, dict):
        result["keys"] = sorted(obj.keys())

        for key in (
            "nodes",
            "edges",
            "snapshots",
            "results",
            "runs",
            "clusters",
        ):
            value = obj.get(key)

            if isinstance(value, (list, dict)):
                result[f"{key}_count"] = len(value)

    return result


def summarize_all():
    return [
        artifact_summary(name)
        for name in sorted(ARTIFACTS)
    ]


def graph_edges():
    graph = load_artifact("enriched")
    edges = graph.get("edges", [])

    if not isinstance(edges, list):
        raise ValueError("Expected edges list")

    return edges



def investigate_sector(sector, limit=20):
    """Investigate real VolatiAI graph edges using a/b endpoints."""

    if not isinstance(sector, str) or not sector:
        raise ValueError("Invalid sector")

    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Invalid limit")

    graph = load_artifact("enriched")
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("Invalid graph structure")

    matches = [
        edge for edge in edges
        if isinstance(edge, dict)
        and sector in (edge.get("a"), edge.get("b"))
    ]

    matches.sort(
        key=lambda e: (
            e.get("q_value", 1),
            -abs(e.get("corr", 0)),
            str(e.get("a", "")),
            str(e.get("b", ""))
        )
    )

    return {
        "sector": sector,
        "node_exists": sector in nodes,
        "total": len(matches),
        "edges": matches[:limit],
        "graph_sha256": artifact_hash("enriched")
    }
