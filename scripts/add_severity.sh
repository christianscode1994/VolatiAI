#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

mkdir -p intelligence_v6/signals
cat > intelligence_v6/signals/severity.py <<'PY'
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
PY

cat > intelligence_v6/tests/test_severity.py <<'PY'
import unittest
from datetime import datetime, timedelta, timezone
from intelligence_v6.signals.severity import classify


class SeverityTests(unittest.TestCase):
    def test_failed_is_error(self):
        self.assertEqual(classify({"state": "failed"}), "error")

    def test_unknown_is_error(self):
        self.assertEqual(classify({"state": "pending"}), "error")

    def test_recent_transition_is_warn(self):
        recent = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        self.assertEqual(classify({"state": "healthy", "last_transition_at": recent}), "warn")

    def test_old_transition_is_info(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat().replace("+00:00", "Z")
        self.assertEqual(classify({"state": "healthy", "last_transition_at": old}), "info")

    def test_steady_state_is_info(self):
        self.assertEqual(classify({"state": "healthy"}), "info")
PY

python3 -m unittest intelligence_v6.tests.test_severity -v
