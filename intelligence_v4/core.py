"""Stateless intelligence primitives. Python standard library only."""

import hashlib
import json
import math
import statistics
from collections import defaultdict


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"),
        allow_nan=False
    )


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) \
        and math.isfinite(x)


def correlation(x, y):
    if len(x) != len(y) or len(x) < 4:
        return None

    if not all(finite(v) for v in x + y):
        return None

    mx = statistics.mean(x)
    my = statistics.mean(y)

    xx = sum((v - mx) ** 2 for v in x)
    yy = sum((v - my) ** 2 for v in y)

    if xx <= 0 or yy <= 0:
        return None

    xy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return max(-1.0, min(1.0, xy / math.sqrt(xx * yy)))


def lagged(x, y, lag):
    """Positive lag: X precedes Y."""
    if lag > 0:
        return x[:-lag], y[lag:]
    if lag < 0:
        return x[-lag:], y[:lag]
    return x, y


def normal_pvalue(r, n):
    """Exploratory Fisher-z approximation under iid assumptions."""
    if n < 5:
        return 1.0

    r = max(-0.999999, min(0.999999, r))
    z = abs(math.atanh(r)) * math.sqrt(n - 3)
    return math.erfc(z / math.sqrt(2))


def bh_adjust(pvalues):
    """Benjamini-Hochberg adjusted p-values."""
    m = len(pvalues)

    if not m:
        return []

    order = sorted(range(m), key=lambda i: pvalues[i])
    result = [1.0] * m
    running = 1.0

    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, pvalues[i] * m / rank)
        result[i] = min(1.0, running)

    return result


def rolling_stability(x, y, window=20):
    if len(x) < window or len(y) < window:
        return None

    values = []

    for i in range(window, min(len(x), len(y)) + 1):
        r = correlation(x[i-window:i], y[i-window:i])
        if r is not None:
            values.append(r)

    if not values:
        return None

    positive = sum(v > 0 for v in values)
    negative = sum(v < 0 for v in values)

    return max(positive, negative) / len(values)


def validate_series(series):
    if not isinstance(series, dict):
        raise ValueError("Expected a mapping of series names to observations")

    clean = {}

    for name, values in sorted(series.items()):
        if not isinstance(name, str) or not name:
            raise ValueError("Invalid series name")

        if not isinstance(values, list):
            raise ValueError(f"{name}: expected list")

        if not all(finite(v) for v in values):
            raise ValueError(f"{name}: non-finite observation")

        clean[name] = [float(v) for v in values]

    return clean


def discover(series, max_lag=5, min_n=20, alpha=0.05,
             min_abs_r=0.3, max_pairs=50000):
    series = validate_series(series)
    names = sorted(series)

    if not isinstance(max_lag, int) or not 0 <= max_lag <= 30:
        raise ValueError("max_lag must be between 0 and 30")

    if not isinstance(min_n, int) or min_n < 5:
        raise ValueError("min_n must be at least 5")

    if not 0 < alpha < 1:
        raise ValueError("Invalid alpha")

    if not 0 <= min_abs_r <= 1:
        raise ValueError("Invalid correlation threshold")

    pair_count = len(names) * (len(names) - 1) // 2

    if pair_count > max_pairs:
        raise ValueError("Pair budget exceeded")

    tests = []

    for i, a in enumerate(names):
        for b in names[i+1:]:
            x, y = series[a], series[b]

            if len(x) != len(y):
                continue

            for lag in range(-max_lag, max_lag + 1):
                xx, yy = lagged(x, y, lag)

                if len(xx) < min_n:
                    continue

                r = correlation(xx, yy)

                if r is None:
                    continue

                p = normal_pvalue(r, len(xx))

                tests.append({
                    "source": a,
                    "target": b,
                    "lag": lag,
                    "n": len(xx),
                    "r": round(r, 8),
                    "p": p,
                    "stability": rolling_stability(
                        xx, yy, min(20, len(xx))
                    )
                })

    adjusted = bh_adjust([t["p"] for t in tests])

    for t, q in zip(tests, adjusted):
        t["q"] = round(q, 10)
        t["p"] = round(t["p"], 10)
        t["status"] = (
            "exploratory_pass"
            if q <= alpha and abs(t["r"]) >= min_abs_r
            else "candidate"
        )
        t["evidence_id"] = digest({
            "source": t["source"],
            "target": t["target"],
            "lag": t["lag"],
            "n": t["n"],
            "r": t["r"],
            "p": t["p"],
            "q": t["q"]
        })

    return {
        "schema": "volatiai.intelligence.v4",
        "method": "lagged_pearson_fisher_z_bh",
        "limitations": [
            "Requires aligned observations",
            "Assumes iid observations for approximate p-values",
            "Autocorrelation can invalidate significance estimates",
            "Exploratory results are not causal claims",
            "Out-of-sample validation required"
        ],
        "series_count": len(names),
        "hypotheses_tested": len(tests),
        "results": tests
    }


def compare_graphs(previous, current):
    def index(graph):
        return {
            (e["source"], e["target"], e["lag"]): e
            for e in graph.get("results", [])
        }

    old = index(previous)
    new = index(current)

    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))

    changed = sorted(
        k for k in set(old) & set(new)
        if old[k].get("status") != new[k].get("status")
    )

    def encode(keys):
        return [
            {"source": a, "target": b, "lag": lag}
            for a, b, lag in keys
        ]

    return {
        "added": encode(added),
        "removed": encode(removed),
        "status_changed": encode(changed)
    }


def contradictions(graph):
    grouped = defaultdict(list)

    for edge in graph.get("results", []):
        if edge.get("status") != "exploratory_pass":
            continue

        key = (edge["source"], edge["target"])
        grouped[key].append(edge)

    conflicts = []

    for key, edges in sorted(grouped.items()):
        signs = {1 if e["r"] > 0 else -1 for e in edges}

        if len(signs) > 1:
            conflicts.append({
                "pair": list(key),
                "lags": sorted(e["lag"] for e in edges),
                "type": "lag_dependent_sign_conflict"
            })

    return conflicts


def empirical_forecast(values, horizon=1):
    """Walk-forward empirical direction baseline, not a calibrated model."""
    if horizon < 1 or len(values) < 20 + horizon:
        raise ValueError("Insufficient observations")

    if not all(finite(v) for v in values):
        raise ValueError("Invalid observations")

    outcomes = [
        int(values[i+horizon] > values[i])
        for i in range(len(values)-horizon)
    ]

    predictions = []
    actual = []

    for i in range(10, len(outcomes)):
        history = outcomes[:i]
        probability = (sum(history) + 1) / (len(history) + 2)
        predictions.append(probability)
        actual.append(outcomes[i])

    brier = statistics.mean(
        (p-y)**2 for p, y in zip(predictions, actual)
    )

    probability_next = (
        sum(outcomes) + 1
    ) / (len(outcomes) + 2)

    return {
        "method": "walk_forward_empirical_direction_baseline",
        "horizon": horizon,
        "probability_up": round(probability_next, 6),
        "brier": round(brier, 6),
        "evaluations": len(actual),
        "limitations": [
            "Baseline only",
            "Not independently calibrated",
            "Overlapping horizons may create dependent outcomes"
        ]
    }


def investigate(graph, sector, limit=20):
    if not 1 <= limit <= 100:
        raise ValueError("Invalid limit")

    edges = [
        e for e in graph.get("results", [])
        if sector in (e["source"], e["target"])
    ]

    edges.sort(
        key=lambda e: (
            e["q"],
            -abs(e["r"]),
            e["source"],
            e["target"],
            e["lag"]
        )
    )

    return {
        "sector": sector,
        "total_edges": len(edges),
        "edges": edges[:limit],
        "graph_digest": digest(graph)
    }
