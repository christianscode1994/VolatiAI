"""Extended analysis: lag/lead correlation and partial correlation.

Companion to graph_v3.py. Adds:
  - paired_lag(a, b, kind_a, kind_b, lag) -> (x, y)
  - analyze_lagged(a, b, kind_a, kind_b, max_lag=3, min_n=30) -> dict | None
  - partial_correlation(r_xy, r_xc, r_yc) -> float | None
  - find_confounders(corr_matrix, x, y, candidates, min_shared=0.5) -> list

Zero deps beyond graph_v3.
"""
from datetime import date, timedelta

import importlib

def _resolve_stats_module():
    for name in ("graph_statistics", "graph_v3", "graph_temporal"):
        try:
            mod = importlib.import_module(name)
        except ImportError:
            continue
        if hasattr(mod, "effective_n") and hasattr(mod, "paired"):
            return mod
    raise ImportError(
        "could not find module exporting effective_n/paired/pearson/transform"
    )

_stats = _resolve_stats_module()
paired = _stats.paired
pearson = _stats.pearson
transform = _stats.transform
correlation_pvalue = _stats.correlation_pvalue
effective_n = _stats.effective_n


def _day_deltas(series, kind):
    """{date_str: delta} for consecutive-day pairs in series."""
    dates = sorted(series)
    out = {}
    for prev, curr in zip(dates, dates[1:]):
        try:
            dp = date.fromisoformat(prev); dc = date.fromisoformat(curr)
        except (ValueError, TypeError):
            continue
        if (dc - dp).days != 1:
            continue
        delta = transform(series[prev], series[curr], kind)
        if delta is not None:
            out[curr] = delta
    return out


def paired_lag(a, b, kind_a, kind_b, lag):
    """x[i] = delta_a at day d; y[i] = delta_b at day d+lag.

    lag > 0: a leads b by `lag` days.
    lag < 0: b leads a by |lag| days.
    """
    a_deltas = _day_deltas(a, kind_a)
    b_deltas = _day_deltas(b, kind_b)
    x, y = [], []
    for d_str, va in a_deltas.items():
        try:
            d = date.fromisoformat(d_str)
        except ValueError:
            continue
        target = (d + timedelta(days=lag)).isoformat()
        if target in b_deltas:
            x.append(va)
            y.append(b_deltas[target])
    return x, y


def analyze_lagged(a, b, kind_a, kind_b, max_lag=3, min_n=30):
    """Scan lags in [-max_lag, +max_lag], return best by |corr|.

    Returns dict with corr, n, p_value, lag, all_lags; or None.
    """
    best = None
    all_lags = {}
    for lag in range(-max_lag, max_lag + 1):
        x, y = paired_lag(a, b, kind_a, kind_b, lag)
        if len(x) < min_n:
            continue
        r = pearson(x, y)
        if r is None:
            continue
        all_lags[lag] = round(r, 4)
        if best is None or abs(r) > abs(best["corr"]):
            best = {
                "corr": r,
                "n": len(x),
                "p_value": correlation_pvalue(r, len(x)),
                "lag": lag,
                "causal": False,
                "all_lags": dict(all_lags),
            }
    return best


def partial_correlation(r_xy, r_xc, r_yc):
    """Partial correlation of x and y given c. None if inputs None or denom 0."""
    if r_xy is None or r_xc is None or r_yc is None:
        return None
    num = r_xy - r_xc * r_yc
    den = ((1 - r_xc ** 2) * (1 - r_yc ** 2)) ** 0.5
    if den == 0:
        return None
    return num / den


def find_confounders(corr_matrix, x, y, candidates, min_shared=0.5):
    """Candidates highly correlated with both x and y, ranked by min(|r_xc|, |r_yc|)."""
    out = []
    for c in candidates:
        if c in (x, y):
            continue
        r_xc = corr_matrix.get((x, c)) or corr_matrix.get((c, x))
        r_yc = corr_matrix.get((y, c)) or corr_matrix.get((c, y))
        if r_xc is None or r_yc is None:
            continue
        if abs(r_xc) < min_shared or abs(r_yc) < min_shared:
            continue
        out.append((c, min(abs(r_xc), abs(r_yc))))
    out.sort(key=lambda t: -t[1])
    return out
