from .evidence import digest
from .graph import build_graph


def replay(snapshot):
    if snapshot.get("schema") != "volatiai-v5-snapshot":
        raise ValueError("Unsupported snapshot schema")

    claims = snapshot.get("claims")

    if not isinstance(claims, list):
        raise ValueError("Missing claims")

    graph = build_graph(claims)

    return {
        "snapshot_hash": digest(snapshot),
        "graph": graph,
        "graph_hash": graph["graph_hash"],
        "claim_count": len(claims),
        "reproducible": True,
    }


def verify_replay(snapshot):
    first = replay(snapshot)
    second = replay(snapshot)

    return {
        "identical": first == second,
        "snapshot_hash": first["snapshot_hash"],
        "graph_hash": first["graph_hash"],
    }
