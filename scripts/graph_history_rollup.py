#!/usr/bin/env python3
"""Roll up daily sector histories into a persistent store.

KV TTL is 31 days; this file is the durable archive. Deduped by
(sector, date). Append-only in spirit — safe to run hourly.
"""
import argparse, json, sys, urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

BASE = "https://sector-slow.fourieranalys.workers.dev"
UA = "VolatiAI/1.0 (+https://volatiai.dev)"
STORE = Path("data/graph_history.jsonl")
ACTIVE = Path("config/active_sectors.json")
REGISTRY = Path("config/graph_metric_registry.json")



def _to_date_str(t):
    """Epoch s/ms | numeric str | 'YYYY-MM-DD...' -> 'YYYY-MM-DD' or None."""
    from datetime import datetime, timezone
    if t is None:
        return None
    if isinstance(t, (int, float)):
        v = float(t)
        if v > 1e12:            # ms
            v /= 1000.0
        if v < 1e8:             # nonsense
            return None
        try:
            return datetime.fromtimestamp(v, tz=timezone.utc).strftime("%Y-%m-%d")
        except (ValueError, OSError, OverflowError):
            return None
    if isinstance(t, str):
        s = t[:10]
        if len(s) == 10 and s[4] == "-" and s[7] == "-":
            return s
        try:
            return _to_date_str(float(t))
        except ValueError:
            return None
    return None


def normalize_history(history):
    """Return {YYYY-MM-DD: float} from any reasonable Worker payload shape."""
    if isinstance(history, dict):
        out = {}
        for k, v in history.items():
            day = _to_date_str(k)
            if day is None:
                continue
            try:
                out[day] = float(v)
            except (ValueError, TypeError):
                pass
        return out
    out = {}
    for item in history or []:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            day = _to_date_str(item[0])
            if day is None:
                continue
            try:
                out[day] = float(item[1])
            except (ValueError, TypeError):
                pass
        elif isinstance(item, dict):
            day = None
            for dkey in ("date", "d", "t", "timestamp", "time"):
                if item.get(dkey) is not None:
                    day = _to_date_str(item[dkey])
                    if day is not None:
                        break
            if day is None:
                continue
            for vkey in ("value", "close", "v", "price", "y"):
                if item.get(vkey) is not None:
                    try:
                        out[day] = float(item[vkey])
                    except (ValueError, TypeError):
                        pass
                    break
    return out


def fetch(sector, timeout=20):
    import subprocess
    url = f"{BASE}/history/{sector}"
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": UA},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        out = subprocess.run(
            ["curl", "-sfL", "--max-time", str(timeout), url],
            capture_output=True, text=True,
        )
        if out.returncode == 0 and out.stdout:
            return json.loads(out.stdout)
        raise


def load_active_sectors():
    if not ACTIVE.exists():
        return []
    data = json.loads(ACTIVE.read_text())
    if isinstance(data, list):
        return [s for s in data if isinstance(s, str)]
    if isinstance(data, dict):
        if "sectors" in data and isinstance(data["sectors"], list):
            return [s for s in data["sectors"] if isinstance(s, str)]
        meta = {"schema_version", "default", "metrics", "version", "meta"}
        return [k for k in data.keys() if k not in meta]
    return []


def load_registry():
    """Returns (sector_names, sector_dict). Handles wrapper + flat shapes."""
    if not REGISTRY.exists():
        return [], {}
    data = json.loads(REGISTRY.read_text())
    if not isinstance(data, dict):
        return [], {}
    if "metrics" in data and isinstance(data["metrics"], dict):
        sectors = data["metrics"]
    else:
        meta = {"schema_version", "default", "metrics", "version", "meta"}
        sectors = {k: v for k, v in data.items()
                   if k not in meta and isinstance(v, dict)}
    return list(sectors.keys()), sectors


def load_registry_sectors():
    names, _ = load_registry()
    return names


def load_store():
    rows = {}
    if not STORE.exists():
        return rows
    for line in STORE.read_text().splitlines():
        if not line.strip(): continue
        try:
            row = json.loads(line)
            rows[(row["sector"], row["date"])] = float(row["value"])
        except (ValueError, KeyError):
            continue
    return rows


def save_store(rows):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".jsonl.tmp")
    with tmp.open("w") as f:
        for (sector, day), value in sorted(rows.items()):
            f.write(json.dumps({"sector": sector, "date": day, "value": value}) + "\n")
    tmp.replace(STORE)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sectors", nargs="*", help="Limit to these sectors")
    p.add_argument("--timeout", type=int, default=20)
    p.add_argument("--stats", action="store_true", help="Report only, no fetch")
    args = p.parse_args()

    if args.stats:
        rows = load_store()
        per = defaultdict(set)
        for s, d in rows: per[s].add(d)
        dates = sorted({d for (_, d) in rows})
        print(f"Rollup: {len(rows)} rows, {len(per)} sectors, {len(dates)} dates")
        if dates: print(f"Range: {dates[0]} .. {dates[-1]}")
        long = sum(1 for v in per.values() if len(v) >= 30)
        print(f"With >=30 days: {long}/{len(per)}")
        sys.exit(0)

    if args.sectors:
        sectors = args.sectors
    else:
        sectors = sorted(
            set(load_active_sectors()) | set(load_registry_sectors())
        )
    if not sectors:
        sys.exit("FAIL: no sectors (neither registry nor active_sectors.json)")

    rows = load_store()
    new = 0
    failed = []

    for i, sector in enumerate(sectors, 1):
        try:
            payload = fetch(sector, timeout=args.timeout)
        except Exception as e:
            failed.append((sector, str(e)[:120]))
            continue
        for d, v in normalize_history(payload.get("history", [])).items():
            if (sector, d) not in rows:
                rows[(sector, d)] = v
                new += 1
        if i % 50 == 0:
            print(f"  ... {i}/{len(sectors)}, {new} new", flush=True)

    save_store(rows)

    per = defaultdict(set)
    for s, d in rows: per[s].add(d)
    dates = sorted({d for (_, d) in rows})
    print(f"Rollup OK: {len(rows)} rows ({new} new), {len(per)} sectors")
    if dates:
        print(f"Range: {dates[0]} .. {dates[-1]} ({len(dates)} days)")
    print(f"With >=30 days: {sum(1 for v in per.values() if len(v) >= 30)}/{len(per)}")
    if failed:
        print(f"FAILED {len(failed)} (showing first 8):")
        for s, e in failed[:8]:
            print(f"  {s}: {e}")

if __name__ == "__main__":
    main()
