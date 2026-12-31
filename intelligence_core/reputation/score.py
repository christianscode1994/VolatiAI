"""Reputation score derived from contradiction resolution history.

reputation.json is deliberately sparse (currently {}). This module treats
reputation as derived, not stored: given a source's wins/losses in resolved
contradictions, produce a bounded score in [0, 1].

  wins - losses ratio, smoothed with a prior of 0.5 (Beta(1,1) style)
  minimum: 0.0, maximum: 1.0

When the caller wants a persisted record, it writes the derived score into
data/reputation.json. This module never writes on import or at module load.
"""
from __future__ import annotations


def score(wins: int, losses: int) -> float:
    """Beta-smoothed win rate in [0, 1]. 0/0 -> 0.5."""
    if wins < 0 or losses < 0:
        raise ValueError("wins/losses must be >= 0")
    return (wins + 1) / (wins + losses + 2)


def update(existing: dict, source: str, won: bool) -> dict:
    """Return a new reputation dict with this resolution applied."""
    out = dict(existing)
    rec = dict(out.get(source) or {"wins": 0, "losses": 0})
    rec["wins" if won else "losses"] += 1
    rec["score"] = score(rec["wins"], rec["losses"])
    out[source] = rec
    return out
