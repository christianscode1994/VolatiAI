"""Self-correction firing: turn contradiction counts into action vocabulary.

The vocabulary (already in data/self_correction.json):
  investigate, monitor_quiet, raise_thresholds, remove_sector

Thresholds (configurable in data/self_correction.json under 'thresholds'):
  N contradictions in window -> investigate
  M contradictions in window -> raise_thresholds
  source in repeated_failures -> remove_sector

This module does not write to data/self_correction.json directly; it returns
actions the caller can emit. State is derived from the observation record at
read time (stateless consumers principle).
"""
from __future__ import annotations
import json, pathlib
from dataclasses import dataclass

DATA = pathlib.Path("data")
DEFAULTS = {"investigate": 3, "raise_thresholds": 10, "window_days": 7}


@dataclass
class Action:
    action: str
    source: str
    reason: str


def _thresholds() -> dict:
    try:
        sc = json.loads((DATA / "self_correction.json").read_text())
        return {**DEFAULTS, **(sc.get("thresholds") or {})}
    except Exception:
        return dict(DEFAULTS)


def actions_for(source: str, contradiction_count: int, is_repeated_failure: bool) -> list[Action]:
    t = _thresholds()
    out: list[Action] = []
    if is_repeated_failure:
        out.append(Action("remove_sector", source,
                          "source is in repeated_failures"))
    if contradiction_count >= t["raise_thresholds"]:
        out.append(Action("raise_thresholds", source,
                          f"{contradiction_count} contradictions in window >= {t['raise_thresholds']}"))
    elif contradiction_count >= t["investigate"]:
        out.append(Action("investigate", source,
                          f"{contradiction_count} contradictions in window >= {t['investigate']}"))
    return out
