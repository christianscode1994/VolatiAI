#!/usr/bin/env python3
"""Iterate active sectors, fetch /signal?readonly=1, persist fired signals.

Only signals with severity in {alert, warn, critical} are captured.
Writes to reports/volatility_signals.jsonl (append-only).
"""
import json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BASE_URL = os.environ.get("VOLATIAI_BASE_URL",
                          "https://sector-slow.fourieranalys.workers.dev")
WORKER_URLS = [
    "https://sector-slow.fourieranalys.workers.dev",
    "https://sector-dense.fourieranalys.workers.dev",
    "https://sector-events.fourieranalys.workers.dev",
]
OUT = REPO / "reports/volatility_signals.jsonl"
ACTIVE_CANDIDATES = [
    REPO / "config/active_sectors.json",
    REPO / "config/sectors.json",
]
FIRED_SEVERITIES = {"alert", "warn", "critical"}


def load_existing_keys(out_path: Path) -> set:
    """Set of (sector, YYYY-MM-DD) already captured. One record per sector per day."""
    from datetime import datetime, timezone
    keys = set()
    if not out_path.exists():
        return keys
    for line in out_path.read_text().splitlines():
        try:
            d = json.loads(line)
            s, ts = d.get("sector"), d.get("captured_at")
            if s and ts:
                day = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                keys.add((s, day))
        except Exception:
            pass
    return keys


def load_sectors():
    for p in ACTIVE_CANDIDATES:
        if p.exists():
            data = json.loads(p.read_text())
            if isinstance(data, list):
                return data
            for key in ("sectors", "active", "active_sectors"):
                if key in data and isinstance(data[key], list):
                    return data[key]
            raise ValueError(f"unrecognized shape in {p}: {list(data)[:10]}")
    raise FileNotFoundError("no active_sectors.json found")


def fetch(sector):
    """Try each worker in order. First 200 wins. 404 falls through."""
    last_err = None
    for base in WORKER_URLS:
        url = f"{base}/{sector}/signal?readonly=1"
        req = urllib.request.Request(url, headers={"User-Agent": "VolatiAI/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                d = json.loads(r.read())
                d["_worker"] = base.rsplit("//", 1)[-1].split(".", 1)[0]
                return sector, d, None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                last_err = "http_404"
                continue
            return sector, None, f"http_{e.code}"
        except Exception as e:
            last_err = str(e)[:120]
            continue
    return sector, None, last_err or "no_worker_responded"


def main():
    from datetime import datetime, timezone
    sectors = load_sectors()
    now_ms = int(time.time() * 1000)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = load_existing_keys(OUT)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    captured, errors = [], []
    skipped_today = 0
    progress = {"done": 0, "total": len(sectors)}
    def tick():
        progress["done"] += 1
        if progress["done"] % 50 == 0:
            print(f"  ... {progress['done']}/{progress['total']} sectors "
                  f"({len(captured)} captured, {len(errors)} errors)", flush=True)

    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(fetch, s) for s in sectors]
        for fut in as_completed(futs):
            time.sleep(0.05)  # gentle pacing for Cloudflare
            sector, d, err = fut.result()
            if err:
                errors.append((sector, err))
                continue
            if not d or not d.get("has_signal"):
                continue
            if (sector, today) in existing:
                skipped_today += 1
                continue
            sev = (d.get("severity") or "").lower()
            if sev not in FIRED_SEVERITIES:
                continue
            delta = d.get("delta") or {}
            if delta.get("current") is None or delta.get("pct_change") is None:
                continue
            captured.append({
                "schema": "volatiai.captured_signal.v1",
                "captured_at": now_ms,
                "sector": sector,
                "worker": d.get("_worker"),
                "severity": sev,
                "confidence": d.get("confidence"),
                "density": d.get("density"),
                "metric": delta.get("metric"),
                "value": delta.get("current"),
                "previous_value": delta.get("previous"),
                "pct_change": delta.get("pct_change"),
                "window_days": delta.get("actual_window_days"),
                "summary": d.get("summary"),
            })

    if captured:
        with open(OUT, "a") as fh:
            for r in captured:
                fh.write(json.dumps(r) + "\n")

    from collections import Counter
    err_kinds = Counter(e.split(":")[0].split()[0] for _, e in errors)
    print(f"captured {len(captured)} signals from {len(sectors)} sectors "
          f"({len(errors)} errors, {skipped_today} already captured today) -> {OUT}")
    if errors:
        print(f"error breakdown: {dict(err_kinds)}")
        for sector, err in errors[:3]:
            print(f"  sample: {sector}: {err}")
    return 0 if captured or not errors else 1


if __name__ == "__main__":
    sys.exit(main())
