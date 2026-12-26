from intelligence_v6.temporal import (
    lagged_relationship,
    regime_diagnostics,
)

from intelligence_v6.graph import (
    detect_contradictions,
)

from intelligence_v6.epistemic import (
    explain_evidence,
)


def investigate(
    source,
    target,
    x,
    y,
    edges=None,
    evidence=None,
):
    edges = edges or []
    evidence = evidence or {}

    return {
        "schema": "volatiai-intelligence-v6",
        "source": source,
        "target": target,
        "temporal": lagged_relationship(x, y),
        "regime": regime_diagnostics(
            x,
            y,
            window=min(20, len(x)),
        ),
        "contradictions":
            detect_contradictions(edges),
        "evidence":
            explain_evidence(evidence),
        "causality_established": False,
    }
