#!/usr/bin/env python3
"""Poll workers, post to Slack on has_signal=true, with per-signal dedupe.

Endpoints come from config/notifier_endpoints.json (see discover_endpoints.py).
Signal identity is context.current_id if present, else a hash of
(sector, summary, severity). Already-notified IDs are skipped across runs.

State lives in .signal-notify-state.json; the workflow force-adds and pushes it.
"""
import concurrent.futures
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ENDPOINTS_FILE = Path("config/notifier_endpoints.json")
STATE_FILE = Path(".signal-notify-state.json")
UA = "VolatiAI-Notifier/1.0 (+https://volatiai.dev)"
MAX_WORKERS = 10
MAX_POSTS_PER_RUN = 20

def load_endpoints():
    if not ENDPOINTS_FILE.exists():
        print(f"ERROR: {ENDPOINTS_FILE} not found", file=sys.stderr)
        return {}
    return json.loads(ENDPOINTS_FILE.read_text())

def load_state():
    if not STATE_FILE.exists():
        return set()
    try:
        data = json.loads(STATE_FILE.read_text())
        n = data.get("notified", [])
        if isinstance(n, list):
            return set(n)
        if isinstance(n, dict):
            out = set()
            for ids in n.values():
                out.update(ids)
            return out
        return set()
    except Exception:
        return set()

def save_state(ids):
    STATE_FILE.write_text(json.dumps({
        "notified": sorted(ids),
        "last_run": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }, indent=2, sort_keys=True) + "\n")

def signal_id(sector, data):
    ctx = data.get("context") or {}
    cur = ctx.get("current_id") or ctx.get("last_event_id")
    if cur:
        return f"{sector}:{cur}"
    raw = f"{sector}|{data.get('summary','')}|{data.get('severity','')}"
    return f"{sector}:sha1:{hashlib.sha1(raw.encode()).hexdigest()[:16]}"

def fetch(sector, url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=10) as r:
            return sector, json.loads(r.read()), None
    except urllib.error.HTTPError as e:
        return sector, None, f"HTTP {e.code}"
    except Exception as e:
        return sector, None, str(e)

def post_slack(webhook, sector, data):
    ctx = data.get("context") or {}
    link = ctx.get("link", "")
    msg = f"*{sector}*: {data.get('summary', 'signal')}"
    if link:
        msg += f"\n<{link}|open>"
    try:
        req = urllib.request.Request(
            webhook,
            data=json.dumps({"text": msg}).encode(),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=10)
        return True, None
    except Exception as e:
        return False, str(e)

def main():
    hook = os.environ.get("SLACK_WEBHOOK")
    if not hook:
        print("SLACK_WEBHOOK not set", file=sys.stderr)
        return 1

    endpoints = load_endpoints()
    if not endpoints:
        print("No endpoints configured", file=sys.stderr)
        return 0

    state = load_state()
    initial = len(state)

    fetched = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(fetch, s, u): s for s, u in endpoints.items()}
        for f in concurrent.futures.as_completed(futs):
            sector, data, err = f.result()
            if err:
                print(f"{sector}: fetch failed: {err}", file=sys.stderr)
            else:
                fetched[sector] = data

    posted = 0
    for sector, data in fetched.items():
        if not data.get("has_signal"):
            continue
        sid = signal_id(sector, data)
        if sid in state:
            print(f"{sector}: already notified ({sid})")
            continue
        if posted >= MAX_POSTS_PER_RUN:
            print(f"{sector}: skipped (cap {MAX_POSTS_PER_RUN})")
            continue
        ok, err = post_slack(hook, sector, data)
        if ok:
            posted += 1
            state.add(sid)
            print(f"{sector}: posted ({sid})")
        else:
            print(f"{sector}: post failed: {err}", file=sys.stderr)

    if len(state) != initial or state:
        save_state(state)

    print(f"posted {posted}, checked {len(endpoints)}, state size {len(state)}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
