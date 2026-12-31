"""Contradiction resolution rule (fail-closed).

Given multiple observations for the same (source, metric) that disagree:

  1. Higher source reliability wins.
  2. Tie -> more recent observation wins.
  3. Tie -> majority value across >=3 observations wins.
  4. Otherwise -> unresolved. Caller should record a self_correction event.

Reliability is derived at read time from source_health_report operational_summary
plus recorded resolution history. No new state file is introduced: the
resolution history is appended to data/self_correction.json which already exists.
"""
from __future__ import annotations
import json, pathlib
from dataclasses import dataclass, field
from typing import Any

DATA = pathlib.Path("data")


@dataclass
class Resolution:
    winner: Any
    rule: str                       # "reliability" | "recency" | "majority" | "unresolved"
    confidence: float               # 0.0..1.0
    unresolved: bool = False
    notes: list[str] = field(default_factory=list)


def _load(path: pathlib.Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def source_reliability(source: str) -> float:
    """Derive a 0..1 reliability score for a source from operational signals.

    - starts at 1.0
    - -0.5 if source is in currently_failed
    - -0.25 if source is in repeated_failures
    - -0.1 if source appears in mixed_observations (historically contradictory)
    - clamped to [0.0, 1.0]
    """
    shr = _load(DATA / "source_health_report.json", {})
    ops = shr.get("operational_summary", {})
    score = 1.0
    if source in set(ops.get("currently_failed", [])):
        score -= 0.5
    if source in set(ops.get("repeated_failures", [])):
        score -= 0.25
    if source in set(ops.get("mixed_observations", [])):
        score -= 0.1
    return max(0.0, min(1.0, score))


def resolve(observations: list[dict], value_key: str = "value") -> Resolution:
    """Resolve contradictory observations for one (source, metric) cell.

    Each observation must have: source, value, ts (string or number).
    """
    if not observations:
        return Resolution(None, "unresolved", 0.0, unresolved=True, notes=["no observations"])
    if len(observations) == 1:
        o = observations[0]
        return Resolution(o.get(value_key), "trivial", source_reliability(o.get("source", "")), notes=[])

    # 1. reliability
    scored = [(source_reliability(o.get("source", "")), o) for o in observations]
    scored.sort(key=lambda t: t[0], reverse=True)
    top_rel, top = scored[0]
    if len(scored) == 1 or scored[1][0] < top_rel:
        return Resolution(top.get(value_key), "reliability", top_rel)

    # 2. recency (ties at top reliability)
    tied = [o for r, o in scored if r == top_rel]
    tied.sort(key=lambda o: o.get("ts", 0), reverse=True)
    if tied[1].get("ts", 0) < tied[0].get("ts", 0):
        return Resolution(tied[0].get(value_key), "recency", top_rel)

    # 3. majority among tied
    from collections import Counter
    counts = Counter(o.get(value_key) for o in tied)
    most_common, n = counts.most_common(1)[0]
    if n >= 2 and len(tied) >= 3:
        return Resolution(most_common, "majority", top_rel)

    # 4. fail closed
    return Resolution(None, "unresolved", top_rel, unresolved=True,
                      notes=[f"{len(observations)} contradictory observations, no rule applied"])
