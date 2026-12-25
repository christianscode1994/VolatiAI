#!/usr/bin/env python3
"""Generate a public signal-activity scorecard from signal_history.jsonl.

Writes docs/activity.json (machine) and docs/activity.html (human).
Served by GitHub Pages if docs/ is published.
"""
import argparse, json, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

def load(path):
    if not path.exists(): return []
    rows = []
    for line in path.open():
        line = line.strip()
        if line:
            try: rows.append(json.loads(line))
            except Exception: pass
    return rows

def pick(row, keys):
    return next((k for k in keys if k in row), None)

def parse_ts(v):
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v/1000 if v > 1e12 else v, timezone.utc)
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", default="reports/signal_history.jsonl")
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--json-out", default="docs/activity.json")
    ap.add_argument("--html-out", default="docs/activity.html")
    args = ap.parse_args()

    history = load(Path(args.jsonl))
    per_sector = defaultdict(lambda: {"fired": 0, "total": 0})

    if history:
        ts_key = pick(history[0], ("timestamp", "ts", "time"))
        s_key  = pick(history[0], ("sector", "name", "id"))
        f_key  = pick(history[0], ("has_signal", "signal", "fired"))
        cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
        for row in history:
            try:
                if parse_ts(row[ts_key]) < cutoff: continue
            except Exception:
                continue
            s = row.get(s_key, "unknown")
            per_sector[s]["total"] += 1
            if f_key and row.get(f_key): per_sector[s]["fired"] += 1

    total = sum(v["total"] for v in per_sector.values())
    fired = sum(v["fired"] for v in per_sector.values())

    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "window_days": args.days,
        "totals": {
            "rows": total,
            "signals_fired": fired,
            "fire_rate_pct": round(100*fired/total, 2) if total else 0,
        },
        "sectors": {
            s: {"fired": v["fired"], "total": v["total"],
                "fire_rate_pct": round(100*v["fired"]/v["total"], 2) if v["total"] else 0}
            for s, v in sorted(per_sector.items(), key=lambda x: -x[1]["fired"])
        },
    }
    Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json_out).write_text(json.dumps(data, indent=2) + "\n")

    html = [
        '<!doctype html><html><head><meta charset="utf-8">',
        '<title>VolatiAI Signal Activity</title>',
        '<style>body{font-family:system-ui;max-width:900px;margin:2rem auto;'
        'padding:0 1rem;color:#111}table{border-collapse:collapse;width:100%}'
        'th,td{border:1px solid #ddd;padding:.4rem .6rem;text-align:left}'
        'th{background:#f5f5f5}.num{text-align:right}</style></head><body>',
        '<h1>VolatiAI Signal Activity</h1>',
        f'<p>Generated {data["generated_at"]}, window {args.days} days</p>',
        f'<p><strong>{total}</strong> evaluations, '
        f'<strong>{fired}</strong> fired '
        f'({data["totals"]["fire_rate_pct"]}%)</p>',
    ]
    if per_sector:
        html.append('<h2>Per-sector</h2><table><tr><th>Sector</th>'
                    '<th class="num">Fired</th><th class="num">Total</th>'
                    '<th class="num">Fire %</th></tr>')
        for s, v in data["sectors"].items():
            html.append(
                f'<tr><td>{s}</td><td class="num">{v["fired"]}</td>'
                f'<td class="num">{v["total"]}</td>'
                f'<td class="num">{v["fire_rate_pct"]}%</td></tr>'
            )
        html.append('</table>')
    html.append('</body></html>')
    Path(args.html_out).write_text("\n".join(html) + "\n")
    print(f"Wrote {args.json_out} and {args.html_out}")
    print(f"  {total} rows, {fired} fired, {len(per_sector)} sectors")
    return 0

if __name__ == "__main__":
    sys.exit(main())
