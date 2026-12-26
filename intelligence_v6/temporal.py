import math
import statistics


def validate_series(values, minimum=8):
    if not isinstance(values, list):
        raise ValueError("Expected list")

    if len(values) < minimum:
        raise ValueError("Insufficient observations")

    if any(
        isinstance(x, bool)
        or not isinstance(x, (int, float))
        or not math.isfinite(x)
        for x in values
    ):
        raise ValueError("Invalid observation")

    return [float(x) for x in values]


def correlation(x, y):
    x = validate_series(x, 4)
    y = validate_series(y, 4)

    if len(x) != len(y):
        raise ValueError("Unequal lengths")

    mx = statistics.fmean(x)
    my = statistics.fmean(y)

    xx = sum((v - mx) ** 2 for v in x)
    yy = sum((v - my) ** 2 for v in y)

    if xx <= 0 or yy <= 0:
        raise ValueError("Constant series")

    xy = sum(
        (a - mx) * (b - my)
        for a, b in zip(x, y)
    )

    return xy / math.sqrt(xx * yy)


def lagged_relationship(x, y, max_lag=5):
    x = validate_series(x)
    y = validate_series(y)

    if len(x) != len(y):
        raise ValueError("Unequal lengths")

    results = []

    for lag in range(max_lag + 1):
        xx = x[:len(x) - lag] if lag else x
        yy = y[lag:] if lag else y

        if len(xx) < 8:
            continue

        try:
            r = correlation(xx, yy)
        except ValueError:
            continue

        results.append({
            "lag": lag,
            "correlation": r,
            "observations": len(xx),
            "causal": False,
        })

    return results


def rolling_correlations(x, y, window=20):
    x = validate_series(x)
    y = validate_series(y)

    if len(x) != len(y):
        raise ValueError("Unequal lengths")

    if window < 4:
        raise ValueError("Window too small")

    results = []

    for end in range(window, len(x) + 1):
        try:
            r = correlation(
                x[end-window:end],
                y[end-window:end],
            )
        except ValueError:
            r = None

        results.append({
            "end_index": end,
            "correlation": r,
        })

    return results


def regime_diagnostics(x, y, window=20):
    rolling = rolling_correlations(x, y, window)

    valid = [
        item["correlation"]
        for item in rolling
        if item["correlation"] is not None
    ]

    if len(valid) < 2:
        return {
            "status": "insufficient_evidence"
        }

    first = valid[0]
    last = valid[-1]

    return {
        "status": "diagnostic",
        "first_correlation": first,
        "last_correlation": last,
        "change": last - first,
        "sign_reversal": first * last < 0,
        "structural_break_confirmed": False,
        "causality_established": False,
    }
