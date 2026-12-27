"""Conservative advanced statistical diagnostics."""

import math
import statistics

from intelligence_v6.production.reproduction import (
    independent_pearson,
)


def chronological_holdout(x, y, fraction=0.25):
    if len(x) != len(y) or len(x) < 24:
        raise ValueError("Insufficient observations")

    if not 0 < fraction < 0.5:
        raise ValueError("Invalid holdout fraction")

    split = int(len(x) * (1 - fraction))

    train_x = x[:split]
    train_y = y[:split]

    test_x = x[split:]
    test_y = y[split:]

    train_r = independent_pearson(
        train_x,
        train_y,
    )

    test_r = independent_pearson(
        test_x,
        test_y,
    )

    return {
        "status": "diagnostic_only",
        "train_r": train_r,
        "holdout_r": test_r,
        "holdout_size": len(test_x),
        "sign_stable": train_r * test_r > 0,
        "limitation": (
            "Chronological correlation stability "
            "does not establish predictive performance"
        ),
    }


def lag1_autocorrelation(values):
    if len(values) < 5:
        raise ValueError("Insufficient observations")

    return independent_pearson(
        values[:-1],
        values[1:],
    )


def effective_sample_size(x, y):
    if len(x) != len(y) or len(x) < 8:
        raise ValueError("Insufficient observations")

    rx = lag1_autocorrelation(x)
    ry = lag1_autocorrelation(y)

    denominator = 1 + rx * ry

    if denominator <= 0:
        raise ValueError(
            "Invalid autocorrelation adjustment"
        )

    estimate = len(x) * (
        (1 - rx * ry) / denominator
    )

    return {
        "method": "lag1-effective-sample-size",
        "estimate": max(
            1,
            min(len(x), estimate),
        ),
        "lag1_x": rx,
        "lag1_y": ry,
        "limitation": (
            "Heuristic adjustment, not a calibrated "
            "time-series confidence interval"
        ),
    }


def independent_crosscheck(x, y):
    """Cross-check Pearson r using a second calculation."""

    primary = independent_pearson(x, y)

    mx = statistics.fmean(x)
    my = statistics.fmean(y)

    covariance = statistics.fmean(
        (a - mx) * (b - my)
        for a, b in zip(x, y)
    )

    variance_x = statistics.fmean(
        (a - mx) ** 2
        for a in x
    )

    variance_y = statistics.fmean(
        (b - my) ** 2
        for b in y
    )

    secondary = covariance / math.sqrt(
        variance_x * variance_y
    )

    return {
        "primary_r": primary,
        "secondary_r": secondary,
        "agreement": math.isclose(
            primary,
            secondary,
            rel_tol=1e-10,
            abs_tol=1e-10,
        ),
    }
