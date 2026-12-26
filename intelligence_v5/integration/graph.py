import math

from .evidence import verify_claim, digest


def fisher_interval(r, n, confidence=0.95):
    if n <= 3:
        raise ValueError("Insufficient observations")

    if not -1 <= r <= 1:
        raise ValueError("Invalid correlation")

    if confidence != 0.95:
        raise ValueError("Only 95% supported")

    # Approximate interval under independent,
    # identically distributed bivariate-normal pairs.
    if abs(r) == 1:
        return [r, r]

    z = math.atanh(r)
    se = 1 / math.sqrt(n - 3)

    return [
        math.tanh(z - 1.959963984540054 * se),
        math.tanh(z + 1.959963984540054 * se),
    ]


def build_edge(claim):
    verification = verify_claim(claim)

    if not verification["verified"]:
        raise ValueError("Unverified evidence")

    result = verification["statistical_verification"]

    r = result["computed_r"]
    n = result["observations"]

    interval = fisher_interval(r, n)

    return {
        "source": claim["source"],
        "target": claim["target"],
        "relationship": "statistical_association",
        "method": result["algorithm"],
        "correlation": r,
        "confidence_interval_95": interval,
        "interval_assumptions": (
            "iid bivariate-normal observations; "
            "no autocorrelation adjustment"
        ),
        "multiple_testing_adjusted": False,
        "causal": False,
        "evidence_hash": claim["claim_hash"],
        "observations_hash": result["observations_hash"],
        "verified": True,
    }


def build_graph(claims):
    edges = [build_edge(c) for c in claims]

    edges.sort(
        key=lambda e: (
            e["source"],
            e["target"],
            e["evidence_hash"],
        )
    )

    nodes = sorted(
        {
            node
            for edge in edges
            for node in (
                edge["source"],
                edge["target"],
            )
        }
    )

    graph = {
        "schema": "volatiai-evidence-graph-v5",
        "nodes": [{"id": n} for n in nodes],
        "edges": edges,
    }

    graph["graph_hash"] = digest(graph)

    return graph
