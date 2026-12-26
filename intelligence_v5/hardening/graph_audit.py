import math


def audit_graph(graph):
    errors = []
    warnings = []

    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    if not isinstance(nodes, list):
        raise ValueError("Invalid nodes")

    if not isinstance(edges, list):
        raise ValueError("Invalid edges")

    ids = []

    for node in nodes:
        if not isinstance(node, dict):
            errors.append("invalid_node")
            continue

        identifier = node.get("id")

        if not isinstance(identifier, str) or not identifier:
            errors.append("missing_node_id")
        else:
            ids.append(identifier)

    if len(ids) != len(set(ids)):
        errors.append("duplicate_nodes")

    known = set(ids)
    seen = set()

    for edge in edges:
        if not isinstance(edge, dict):
            errors.append("invalid_edge")
            continue

        source = edge.get("source")
        target = edge.get("target")

        if source not in known or target not in known:
            errors.append("dangling_edge")

        key = (
            source,
            target,
            edge.get("relationship"),
            edge.get("evidence_hash"),
        )

        if key in seen:
            errors.append("duplicate_edge")

        seen.add(key)

        r = edge.get("correlation")

        if r is not None:
            if (
                isinstance(r, bool)
                or not isinstance(r, (int, float))
                or not math.isfinite(r)
                or not -1 <= r <= 1
            ):
                errors.append("invalid_correlation")

        if edge.get("causal") is True:
            warnings.append("causal_claim_requires_review")

        if not edge.get("evidence_hash"):
            warnings.append("missing_evidence_hash")

        if edge.get("multiple_testing_adjusted") is False:
            warnings.append("unadjusted_multiple_testing")

    return {
        "valid": not errors,
        "errors": sorted(set(errors)),
        "warnings": sorted(set(warnings)),
        "node_count": len(nodes),
        "edge_count": len(edges),
    }
