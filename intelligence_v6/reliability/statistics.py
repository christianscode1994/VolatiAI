import math
import statistics

from intelligence_v6.temporal import correlation


def lag1_autocorrelation(values):
    if len(values) < 8:
        raise ValueError("Insufficient observations")

    return correlation(
        values[:-1],
        values[1:],
    )


def effective_sample_size(x, y):
    if len(x) != len(y):
        raise ValueError("Unequal lengths")

    n = len(x)

    rx = lag1_autocorrelation(x)
    ry = lag1_autocorrelation(y)

    product = rx * ry

    if product <= -0.99:
        return {
            "effective_n": None,
            "status": "unstable_estimate",
        }

    estimate = n * (1 - product) / (1 + product)

    return {
        "effective_n": max(
            1.0,
            min(float(n), estimate),
        ),
        "status": "approximation",
        "assumption": "lag1_autocorrelation_model",
    }


def bonferroni(pvalues):
    m = len(pvalues)

    if m == 0:
        return []

    for p in pvalues:
        if (
            isinstance(p, bool)
            or not isinstance(p, (int, float))
            or not math.isfinite(p)
            or not 0 <= p <= 1
        ):
            raise ValueError("Invalid p-value")

    return [
        min(1.0, p * m)
        for p in pvalues
    ]


def structural_break_diagnostic(x, y):
    if len(x) != len(y) or len(x) < 24:
        return {
            "status": "insufficient_data",
        }

    middle = len(x) // 2

    try:
        first = correlation(
            x[:middle],
            y[:middle],
        )

        second = correlation(
            x[middle:],
            y[middle:],
        )

    except ValueError:
        return {
            "status": "invalid_series",
        }

    return {
        "status": "descriptive",
        "first_half_correlation": first,
        "second_half_correlation": second,
        "difference": second - first,
        "formal_break_test": False,
        "significance_established": False,
    }
