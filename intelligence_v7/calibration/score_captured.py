"""Score captured volatility signals against current /signal values.

For each row in reports/volatility_signals.jsonl whose age > its severity
window, fetch current value and label hit/miss/inconclusive.
Appends to reputation/outcomes.jsonl.
"""
from __future__ import annotations
import json, os, sys, time, urllib.request, urllib.error
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
BASE_URL = os.environ.get("VOLATIAI_BASE_URL",
                          "https://sector-slow.fourieranalys.workers.dev")
CAPTURED = REPO / "reports/volatility_signals.jsonl"
OUTCOMES = REPO / "reputation/outcomes.jsonl"

WINDOW_DAYS = {"alert": 7, "warn": 3, "critical": 14}
CONFIRM_PCT = float(os.environ.get("VOLATIAI_CONFIRM_PCT", "2.0"))
NOISE_PCT   = float(os.environ.get("VOLATIAI_NOISE_PCT",   "0.5"))


def fetch_current(sector):
    try:
        with urllib.request.urlopen(
            f"{BASE_URL}/{sector}/signal?readonly=1", timeout=15) as r:
            d = json.loads(r.read())
        cur = (d.get("delta") or {}).get("current")
        return float(cur) if isinstance(cur, (int, float)) else None
    except (urllib.error.URLError, urllib.error.HTTPError, Exception):
        return None


def scored_ids():
    if not OUTCOMES.exists():
        return set()
    ids = set()
    for line in OUTCOMES.read_text().splitlines():
        try:
            r = json.loads(line)
            if r.get("signal_id"):
                ids.add(r["signal_id"])
        except Exception:
            pass
    return ids


def sig_id(rec):
    return f"{rec['sector']}-{rec['captured_at']}"


def classify(fired, current, direction):
    if fired in (None, 0) or current is None:
        return "inconclusive", None
    pct = (current - fired) / abs(fired) * 100.0
    if direction == "up"   and pct >=  CONFIRM_PCT: return "hit", pct
    if direction == "down" and pct <= -CONFIRM_PCT: return "hit", pct
    if abs(pct) <= NOISE_PCT:                       return "inconclusive", pct
    return "miss", pct


def main():
    if not CAPTURED.exists():
        print("no captured signals — run capture_signals.py first", file=sys.stderr)
        return 1
    seen = scored_ids()
    now_ms = int(time.time() * 1000)
    new_outcomes = []

    for line in CAPTURED.read_text().splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        sid = sig_id(r)
        if sid in seen:
            continue
        cap = r.get("captured_at")
        if not cap or r.get("value") in (None, 0):
            continue
        sev = (r.get("severity") or "alert").lower()
        window_ms = WINDOW_DAYS.get(sev, 7) * 86400 * 1000
        if now_ms - cap < window_ms:
            continue

        current = fetch_current(r["sector"])
        if current is None:
            continue
        pct = r.get("pct_change")
        if pct is None or pct == 0:
            continue
        direction = "up" if pct > 0 else "down"
        outcome, actual_pct = classify(float(r["value"]), current, direction)

        new_outcomes.append({
            "schema": "volatiai.outcome.v1",
            "signal_id": sid,
            "sector": r["sector"],
            "signal_type": sev,
            "fired_at": cap,
            "fired_value": float(r["value"]),
            "severity": sev,
            "direction": direction,
            "magnitude_pct": pct,
            "outcome_window_ms": window_ms,
            "scored_at": now_ms,
            "current_value": current,
            "actual_change_pct": actual_pct,
            "outcome": outcome,
            "confirmed_threshold_pct": CONFIRM_PCT,
            "noise_threshold_pct": NOISE_PCT,
            "confidence_at_fire": r.get("confidence"),
        })

    if new_outcomes:
        OUTCOMES.parent.mkdir(parents=True, exist_ok=True)
        with open(OUTCOMES, "a") as fh:
            for o in new_outcomes:
                fh.write(json.dumps(o) + "\n")
    print(f"scored {len(new_outcomes)} new signals -> {OUTCOMES}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
