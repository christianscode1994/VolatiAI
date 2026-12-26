from intelligence_v6.temporal import (
    regime_diagnostics,
)

from intelligence_v6.reliability.statistics import (
    structural_break_diagnostic,
)


def assess_robustness(claim):
    observations = claim.get("observations", {})

    x = observations.get("x")
    y = observations.get("y")

    if not isinstance(x, list) or not isinstance(y, list):
        return {
            "status": "insufficient_evidence",
        }

    if len(x) != len(y) or len(x) < 24:
        return {
            "status": "insufficient_evidence",
        }

    try:
        return {
            "status": "diagnostic_only",
            "regime": regime_diagnostics(
                x,
                y,
                window=20,
            ),
            "structural_break":
                structural_break_diagnostic(x, y),
            "formal_robustness_verified": False,
        }

    except (ValueError, TypeError):
        return {
            "status": "invalid_observations",
        }
