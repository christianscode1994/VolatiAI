#!/usr/bin/env python3
"""Signal quality diagnostic for VolatiAI. Re-runnable, no network, no KV."""
import json, pathlib, os, csv, datetime, subprocess
from collections import Counter

def load(p):
    try: return json.loads(pathlib.Path(p).read_text())
    except Exception: return None

def mt(p):
    try: return datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M")
    except: return "?"

def age_hours(p):
    try: return (datetime.datetime.now().timestamp() - os.path.getmtime(p)) / 3600
    except: return 999

print("═══ VOLATIAI SIGNAL QUALITY DIAGNOSTIC ═══")
print()

print("── config files ──")
for f in sorted(pathlib.Path("config").glob("*")):
    if f.is_file():
        print(f"  {f.name:40s} {f.stat().st_size:8d}B  {mt(f)}")
print()

active = load("config/active_sectors.json") or []
sectors = load("config/sectors.json") or {}
licenses = load("config/source_licenses.json") or {}
contracts = load("config/sector_contracts.json") or {}

print("── coverage math ──")
print(f"  active_sectors:   {len(active)}")
print(f"  sectors (cat):    {len(sectors)}")
print(f"  source_licenses:  {len(licenses)}")
print(f"  sector_contracts: {len(contracts)}")
if isinstance(contracts, dict) and contracts:
    types = Counter(v.get("type", "?") for v in contracts.values() if isinstance(v, dict))
    print(f"  contract types:   {dict(types)}")
if isinstance(active, list):
    act = set(active)
    con = set(contracts.keys()) if isinstance(contracts, dict) else set()
    lic = set(licenses.keys()) if isinstance(licenses, dict) else set()
    print(f"  active∩contract:  {len(act & con)} / {len(act)}")
    print(f"  active∩license:   {len(act & lic)} / {len(act)}")
    unlic = sorted(act - lic)[:5]
    if unlic: print(f"  unlicensed sample: {unlic}")

print()
print("── unit declarations source ──")
r = subprocess.run(["grep", "-rn", "declaredActive", "scripts/", "--include=*.py"],
                   capture_output=True, text=True)
for line in r.stdout.splitlines()[:8]:
    print(f"  {line[:120]}")

print()
print("── directory freshness ──")
for d in ["data", "docs", "analytics", "history", "reports"]:
    p = pathlib.Path(d)
    if p.is_dir():
        fs = [f for f in p.glob("*") if f.is_file()]
        if fs:
            print(f"  {d:12s} {len(fs):4d} files   newest {min(age_hours(f) for f in fs):6.1f}h   oldest {max(age_hours(f) for f in fs):6.1f}h")

print()
print("── docs/ dashboards ──")
for name in ["latest.json", "health.json", "intel.json", "summary.json",
             "reliability.json", "sector_reliability.json"]:
    p = pathlib.Path("docs") / name
    if p.exists():
        d = load(p)
        keys = list(d.keys())[:6] if isinstance(d, dict) else "?"
        print(f"  {name:28s} {p.stat().st_size:7d}B  {mt(p)}  keys={keys}")

print()
print("── docs/latest.json ──")
latest = load("docs/latest.json")
if isinstance(latest, dict):
    for k in list(latest.keys())[:15]:
        v = latest[k]
        if isinstance(v, (list, dict)) and len(str(v)) > 150:
            print(f"  {k}: {type(v).__name__}({len(v)})")
        else:
            print(f"  {k}: {v}")

print()
print("── calibration_log.csv ──")
p = pathlib.Path("calibration_log.csv")
if p.exists():
    rows = list(csv.DictReader(p.open()))
    print(f"  rows: {len(rows)}")
    if rows:
        print(f"  columns: {list(rows[0].keys())}")
        for r in rows[-3:]:
            print(f"  {dict(list(r.items())[:5])}")

print()
print("── signal notify state ──")
p = pathlib.Path(".volatiai-signal-notify-state.json")
if p.exists():
    d = load(p)
    if isinstance(d, dict):
        print(f"  keys: {list(d.keys())[:8]}")
        for k in ["sectors", "last_signal", "last_run", "fired"]:
            if k in d:
                v = d[k]
                print(f"  {k}: {len(v) if isinstance(v, (list, dict)) else v}")

print()
print("── data/ recent ──")
dp = pathlib.Path("data")
if dp.is_dir():
    fs = sorted([f for f in dp.glob("*") if f.is_file()],
                key=lambda f: f.stat().st_mtime, reverse=True)[:8]
    for f in fs:
        print(f"  {f.name:44s} {f.stat().st_size:8d}B  {mt(f)}")

print()
print("── analytics/ ──")
ap = pathlib.Path("analytics")
if ap.is_dir():
    fs = sorted([f for f in ap.glob("*") if f.is_file()],
                key=lambda f: f.stat().st_mtime, reverse=True)[:8]
    for f in fs:
        print(f"  {f.name:44s} {f.stat().st_size:8d}B  {mt(f)}")

print()
print("── workers ──")
for w in sorted(pathlib.Path("workers").glob("*")):
    if w.is_dir() and (w / "wrangler.toml").exists():
        print(f"  {w.name}")
