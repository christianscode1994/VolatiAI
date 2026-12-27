"""Conservative statistical uncertainty diagnostics."""

import math
from statistics import NormalDist

from intelligence_v6.production.reproduction import (
    independent_pearson,
)


def fisher_interval(x, y, alpha=0.05):
    """Approximate Fisher-z CI under independent paired observations."""

    n = len(x)

    if n != len(y) or n <= 3:
        raise ValueError("Insufficient observations")

    if not 0 < alpha < 1:
        raise ValueError("Invalid alpha")

    r = independent_pearson(x, y)

    if abs(r) >= 1:
        raise ValueError(
            "Perfect correlation requires special handling"
        )

    z = math.atanh(r)
    standard_error = 1 / math.sqrt(n - 3)

    critical = NormalDist().inv_cdf(
        1 - alpha / 2
    )

    return {
        "method": "fisher-z",
        "estimate": r,
        "lower": math.tanh(
            z - critical * standard_error
        ),
        "upper": math.tanh(
            z + critical * standard_error
        ),
        "sample_size": n,
        "alpha": alpha,
        "assumptions": [
            "Independent paired observations",
            "Approximate bivariate normality",
            "No unmodeled serial dependence",
        ],
    }


def bonferroni_alpha(alpha, comparisons):
    if not 0 < alpha < 1:
        raise ValueError("Invalid alpha")

    if (
        isinstance(comparisons, bool)
        or not isinstance(comparisons, int)
        or comparisons < 1
    ):
        raise ValueError("Invalid comparison count")

    return alpha / comparisons


def temporal_stability(x, y, minimum=12):
    if len(x) != len(y):
        raise ValueError("Unequal observation lengths")

    if len(x) < 2 * minimum:
        return {
            "status": "insufficient_evidence",
        }

    midpoint = len(x) // 2

    first = independent_pearson(
        x[:midpoint],
        y[:midpoint],
    )

    second = independent_pearson(
        x[midpoint:],
        y[midpoint:],
    )

    return {
        "status": "diagnostic_only",
        "first_half_r": first,
        "second_half_r": second,
        "absolute_difference": abs(first - second),
    }


def leave_one_out_sensitivity(x, y):
    if len(x) != len(y) or len(x) < 5:
        raise ValueError("Insufficient observations")

    values = [
        independent_pearson(
            x[:i] + x[i + 1:],
            y[:i] + y[i + 1:],
        )
        for i in range(len(x))
    ]

    return {
        "minimum_r": min(values),
        "maximum_r": max(values),
        "range": max(values) - min(values),
        "status": "diagnostic_only",
    }


def assess_claim(claim, comparisons=1):
    observations = claim.get("observations", {})

    x = observations.get("x")
    y = observations.get("y")

    if not isinstance(x, list) or not isinstance(y, list):
        return {
            "status": "insufficient_evidence",
            "formal_robustness_verified": False,
        }

    try:
        interval = fisher_interval(
            x,
            y,
            alpha=bonferroni_alpha(
                0.05,
                comparisons,
            ),
        )

        stability = temporal_stability(x, y)
        sensitivity = leave_one_out_sensitivity(x, y)

        return {
            "status": "diagnostic_only",
            "confidence_interval": interval,
            "temporal_stability": stability,
            "sensitivity": sensitivity,
            "formal_robustness_verified": False,
            "causality_established": False,
        }

    except (ValueError, TypeError, OverflowError):
        return {
            "status": "insufficient_evidence",
            "formal_robustness_verified": False,
            "causality_established": False,
        }
