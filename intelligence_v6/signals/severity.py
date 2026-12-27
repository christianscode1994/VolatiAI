"""Canonical severity classification for signals.

Contract:
    error  — the sector is currently failed
    warn   — the sector is healthy but transitioned in the last 24h
    info   — steady-state healthy

No other inputs change the classification. Do not add heuristics here; if a
new case is needed, add a test first.
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from typing import Literal

Severity = Literal["info", "warn", "error"]


def classify(signal: dict) -> Severity:
    if signal.get("state") == "failed":
        return "error"
    if signal.get("state") != "healthy":
        return "error"  # unknown state is at least as bad as failed
    last = signal.get("last_transition_at")
    if last:
        try:
            t = datetime.fromisoformat(last.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) - t <= timedelta(hours=24):
                return "warn"
        except ValueError:
            return "warn"
    return "info"
