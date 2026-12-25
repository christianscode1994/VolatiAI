"""VolatiAI advanced graph intelligence. Read-only and deterministic."""

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRAPH_PATH = ROOT / "data/graph_enriched.json"
SNAPSHOT_PATH = ROOT / "data/graph_snapshot.json"


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"),
        allow_nan=False
    )


def sha256(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def load_json(path):
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)


def load_graph():
    return load_json(GRAPH_PATH)


def edge_key(edge):
    return tuple(sorted((edge["a"], edge["b"])))


def validate_graph(graph):
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("Invalid graph containers")

    if not all(isinstance(n, str) for n in nodes):
        raise ValueError("Nodes must be strings")

    if len(nodes) != len(set(nodes)):
        raise ValueError("Duplicate node identifiers")

    node_set = set(nodes)
    seen = set()

    for edge in edges:
        if not isinstance(edge, dict):
            raise ValueError("Invalid edge")

        a, b = edge.get("a"), edge.get("b")

        if a not in node_set or b not in node_set:
            raise ValueError(f"Unknown endpoint: {a}, {b}")

        if a == b:
            raise ValueError("Self-loop detected")

        key = edge_key(edge)

        if key in seen:
            raise ValueError(f"Duplicate edge: {key}")

        seen.add(key)

        for field in ("corr", "p_value", "q_value"):
            value = edge.get(field)

            if not isinstance(value, (int, float)) \
                    or isinstance(value, bool) \
                    or not math.isfinite(value):
                raise ValueError(f"Invalid {field}")

        if abs(edge["corr"]) > 1:
            raise ValueError("Correlation outside [-1,1]")

        if not 0 <= edge["p_value"] <= 1:
            raise ValueError("Invalid p-value")

        if not 0 <= edge["q_value"] <= 1:
            raise ValueError("Invalid q-value")

    return {
        "valid": True,
        "nodes": len(nodes),
        "edges": len(edges),
        "graph_sha256": sha256(graph)
    }


def evidence_bundle(edge, graph):
    """Proof of recorded edge integrity, not proof of statistical truth."""

    graph_hash = sha256(graph)

    claim = {
        "a": edge["a"],
        "b": edge["b"],
        "relation": edge.get("relation"),
        "causal": edge.get("causal", False),
        "correlation": edge.get("corr"),
        "observations": edge.get("n"),
        "p_value": edge.get("p_value"),
        "q_value": edge.get("q_value"),
        "best_lag": edge.get("best_lag"),
        "confounder": edge.get("confounder"),
        "partial_corr": edge.get("partial_corr"),
        "backtest_status": edge.get("backtest_status")
    }

    bundle = {
        "schema": "volatiai.evidence.v4",
        "claim": claim,
        "edge": edge,
        "source_artifact": "data/graph_enriched.json",
        "source_artifact_sha256": graph_hash,
        "edge_sha256": sha256(edge),
        "verification_scope": "record_integrity_only",
        "limitations": [
            "Underlying observations not embedded",
            "Original source API responses not embedded",
            "Statistics not independently recomputed",
            "Correlation does not establish causation"
        ]
    }

    bundle["bundle_sha256"] = sha256(bundle)
    return bundle


def verify_bundle(bundle, graph):
    if bundle.get("schema") != "volatiai.evidence.v4":
        return {"valid": False, "reason": "schema_mismatch"}

    stored = bundle.get("bundle_sha256")
    unsigned = {
        k: v for k, v in bundle.items()
        if k != "bundle_sha256"
    }

    if sha256(unsigned) != stored:
        return {"valid": False, "reason": "bundle_modified"}

    if sha256(graph) != bundle.get("source_artifact_sha256"):
        return {"valid": False, "reason": "graph_changed"}

    edge = bundle.get("edge")

    if not isinstance(edge, dict):
        return {"valid": False, "reason": "invalid_edge"}

    if sha256(edge) != bundle.get("edge_sha256"):
        return {"valid": False, "reason": "edge_modified"}

    if edge not in graph.get("edges", []):
        return {"valid": False, "reason": "edge_not_in_graph"}

    expected = evidence_bundle(edge, graph)

    if expected != bundle:
        return {"valid": False, "reason": "bundle_inconsistent"}

    return {
        "valid": True,
        "scope": "record_integrity_only",
        "edge_sha256": sha256(edge)
    }


def coverage(graph):
    validate_graph(graph)

    nodes = graph["nodes"]
    edges = graph["edges"]
    degree = Counter()

    for edge in edges:
        degree[edge["a"]] += 1
        degree[edge["b"]] += 1

    connected = sorted(n for n in nodes if degree[n] > 0)
    isolated = sorted(n for n in nodes if degree[n] == 0)

    return {
        "nodes": len(nodes),
        "edges": len(edges),
        "connected_nodes": len(connected),
        "isolated_nodes": len(isolated),
        "coverage_ratio": round(
            len(connected) / len(nodes), 6
        ) if nodes else 0,
        "isolated_identifiers": isolated,
        "degree_ranking": [
            {"sector": n, "degree": d}
            for n, d in sorted(
                degree.items(),
                key=lambda item: (-item[1], item[0])
            )
        ],
        "limitations": [
            "Isolation does not establish source failure",
            "Rejected hypotheses are not available in this artifact"
        ]
    }


def lifecycle(previous, current):
    """Compare two actual enriched graph objects."""

    validate_graph(previous)
    validate_graph(current)

    old = {edge_key(e): e for e in previous["edges"]}
    new = {edge_key(e): e for e in current["edges"]}

    changes = []

    for key in sorted(set(old) | set(new)):
        before = old.get(key)
        after = new.get(key)

        if before is None:
            status = "added"

        elif after is None:
            status = "removed"

        else:
            old_corr = before["corr"]
            new_corr = after["corr"]

            if old_corr * new_corr < 0:
                status = "sign_reversed"
            elif abs(new_corr) < abs(old_corr) - 0.1:
                status = "weakened"
            elif abs(new_corr) > abs(old_corr) + 0.1:
                status = "strengthened"
            else:
                status = "stable"

        changes.append({
            "a": key[0],
            "b": key[1],
            "status": status,
            "previous_corr": (
                before["corr"] if before else None
            ),
            "current_corr": (
                after["corr"] if after else None
            )
        })

    return {
        "previous_sha256": sha256(previous),
        "current_sha256": sha256(current),
        "changes": changes,
        "counts": dict(Counter(
            c["status"] for c in changes
        )),
        "note": "Heuristic lifecycle labels, not statistical validation"
    }


def investigate(graph, sector, limit=20):
    validate_graph(graph)

    if not isinstance(sector, str) or not sector:
        raise ValueError("Invalid sector")

    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Invalid limit")

    matches = [
        e for e in graph["edges"]
        if sector in (e["a"], e["b"])
    ]

    matches.sort(
        key=lambda e: (
            e["q_value"],
            -abs(e["corr"]),
            edge_key(e)
        )
    )

    return {
        "sector": sector,
        "node_exists": sector in graph["nodes"],
        "total_relationships": len(matches),
        "graph_sha256": sha256(graph),
        "relationships": [
            {
                "edge": e,
                "evidence": evidence_bundle(e, graph)
            }
            for e in matches[:limit]
        ]
    }


def tools_manifest():
    return {
        "schema": "volatiai.agent-tools.v4",
        "read_only": True,
        "tools": [
            {
                "name": "graph_coverage",
                "description": "Audit graph connectivity"
            },
            {
                "name": "investigate_sector",
                "description": "Return evidence-linked relationships"
            },
            {
                "name": "verify_evidence",
                "description": "Verify a recorded evidence bundle"
            },
            {
                "name": "compare_graphs",
                "description": "Compare graph snapshots"
            }
        ]
    }
