import math


SCHEMA_VERSION = "volatiai-relationship-metadata-v1"


def classify_snapshot(snapshot):
    if not isinstance(snapshot, dict):
        return "invalid"

    if (
        "timestamp" in snapshot
        and "nodes" in snapshot
        and "edges" in snapshot
    ):
        return "historical_graph_snapshot"

    if (
        "signature" in snapshot
        and "signed_at" in snapshot
    ):
        if "prev_hash" in snapshot:
            return "signed_intelligence_snapshot"

        return "individually_signed_snapshot"

    if "observations" in snapshot:
        return "statistical_evidence_bundle"

    return "unknown"


def validate_semantic_edge(edge):
    errors = []

    if not isinstance(edge, dict):
        return ["invalid_edge"]

    for field in ("source", "target", "relation"):
        value = edge.get(field)

        if not isinstance(value, str) or not value:
            errors.append(f"invalid_{field}")

    weight = edge.get("weight")

    if weight is not None:
        if (
            isinstance(weight, bool)
            or not isinstance(weight, (int, float))
            or not math.isfinite(weight)
        ):
            errors.append("invalid_weight")

    if edge.get("verified") is True:
        errors.append("unsupported_verified_claim")

    if edge.get("causal") is True:
        errors.append("unsupported_causal_claim")

    return errors




def normalize_nodes(nodes):
    """
    Validate supported node representations.

    Dictionary:
        {"copper": 91, "shipping": 87}

    List:
        [{"id": "copper"}, {"id": "shipping"}]

    Returns identifiers without inventing nodes.
    """

    errors = []
    identifiers = []

    if isinstance(nodes, dict):
        for identifier, value in nodes.items():
            if not isinstance(identifier, str) or not identifier:
                errors.append("invalid_node_id")
                continue

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                errors.append(f"invalid_node_value:{identifier}")

            identifiers.append(identifier)

    elif isinstance(nodes, list):
        for node in nodes:
            if not isinstance(node, dict):
                errors.append("invalid_node")
                continue

            identifier = node.get("id")

            if not isinstance(identifier, str) or not identifier:
                errors.append("invalid_node_id")
                continue

            identifiers.append(identifier)

    else:
        errors.append("invalid_nodes")

    if len(identifiers) != len(set(identifiers)):
        errors.append("duplicate_nodes")

    return set(identifiers), errors


def validate_semantic_graph(graph):
    if not isinstance(graph, dict):
        return {
            "valid": False,
            "errors": ["invalid_graph"],
        }

    nodes, errors = normalize_nodes(
        graph.get("nodes")
    )

    edges = graph.get("edges")

    if not isinstance(edges, list):
        errors.append("invalid_edges")
        edges = []

    seen = set()

    for index, edge in enumerate(edges):
        edge_errors = validate_semantic_edge(edge)

        errors.extend(
            f"edge_{index}:{error}"
            for error in edge_errors
        )

        if not isinstance(edge, dict):
            continue

        source = edge.get("source")
        target = edge.get("target")

        if source not in nodes:
            errors.append(
                f"edge_{index}:missing_source_node"
            )

        if target not in nodes:
            errors.append(
                f"edge_{index}:missing_target_node"
            )

        key = (
            source,
            target,
            edge.get("relation"),
        )

        if key in seen:
            errors.append(
                f"edge_{index}:duplicate_relationship"
            )

        seen.add(key)

    return {
        "valid": not errors,
        "errors": sorted(set(errors)),
        "node_count": len(nodes),
        "edge_count": len(edges),
    }
