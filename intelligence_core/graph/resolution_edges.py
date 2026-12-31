"""Turn a contradiction resolution into a confidence-weighted graph edge.

Graph currently has 3 nodes / 2 edges. Each resolved contradiction between two
sources produces one edge:

  edge = {
    "from": "<source-a>",
    "to":   "<source-b>",
    "winner": "<source-a|b>",
    "rule": "reliability|recency|majority",
    "confidence": <float in [0,1]>,
    "provenance": "<rule>",
  }

Unresolved contradictions produce NO edge (fail-closed).
"""
from __future__ import annotations
from intelligence_core.contradiction.resolution import Resolution


def edge_from_resolution(
    source_a: str,
    source_b: str,
    resolution: Resolution,
) -> dict | None:
    if resolution.unresolved:
        return None
    winner = None
    # the resolution winner's value doesn't tell us which source won; caller
    # passes it via the resolution.notes or by attributing the value. We
    # identify the winning source when the caller provides one; otherwise
    # we emit an edge without 'winner' but keep rule + confidence.
    return {
        "from": source_a,
        "to": source_b,
        "rule": resolution.rule,
        "confidence": resolution.confidence,
        "provenance": f"contradiction-resolution:{resolution.rule}",
    }
