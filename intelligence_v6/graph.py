from collections import defaultdict


def relationship_key(edge):
    return (
        edge.get("source"),
        edge.get("target"),
        edge.get("method"),
    )


def detect_contradictions(edges):
    groups = defaultdict(list)

    for edge in edges:
        groups[relationship_key(edge)].append(edge)

    contradictions = []

    for key, group in groups.items():
        positive = [
            e for e in group
            if isinstance(e.get("correlation"), (int, float))
            and e["correlation"] > 0
        ]

        negative = [
            e for e in group
            if isinstance(e.get("correlation"), (int, float))
            and e["correlation"] < 0
        ]

        if positive and negative:
            contradictions.append({
                "relationship": key,
                "type": "sign_disagreement",
                "evidence_count": len(group),
                "interpretation": (
                    "Potential regime difference, "
                    "source disagreement or instability"
                ),
            })

    return contradictions


def classify_relationship(edge):
    if edge.get("causal") is True:
        return {
            "status": "requires_causal_validation"
        }

    if not edge.get("evidence_hash"):
        return {
            "status": "unverified"
        }

    if edge.get("verified") is True:
        return {
            "status": "direct_evidence"
        }

    return {
        "status": "hypothesis"
    }


def infer_indirect_relationships(edges):
    """
    Generate hypotheses only.

    Never promote transitive paths into evidence.
    """

    hypotheses = []

    for a in edges:
        for b in edges:
            if a.get("target") != b.get("source"):
                continue

            if a.get("source") == b.get("target"):
                continue

            hypotheses.append({
                "source": a.get("source"),
                "target": b.get("target"),
                "via": a.get("target"),
                "status": "untested_hypothesis",
                "verified": False,
                "causal": False,
            })

    return hypotheses
