#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "═══ $* ═══"; }

hdr "BUG 1: docs/latest.json — all six signals are 0"
$PY - <<'PY'
import json, pathlib
d = json.loads(pathlib.Path("docs/latest.json").read_text())
print("  top-level keys:", list(d.keys()))
print("  sectors count:", len(d.get("sectors", [])))
sig_fields = ["trend_acceleration","narrative_velocity","whale_pressure",
              "spoofing_probability","chain_truth","sector_growth"]
for k in sig_fields:
    print(f"  {k}: {d.get(k)}")
sectors = d.get("sectors", [])
if sectors:
    print("  first sector entry:", json.dumps(sectors[0])[:300])
    print("  second:", json.dumps(sectors[1])[:300] if len(sectors) > 1 else "-")
    # count non-zero values across sector entries
    nonzero = 0
    for s in sectors:
        if isinstance(s, dict):
            for k, v in s.items():
                if isinstance(v, (int, float)) and v != 0 and k not in ("timestamp","count","rank"):
                    nonzero += 1
    print(f"  sector entries with any nonzero numeric: {nonzero}/{len(sectors)}")
PY
echo
echo "  --- where do these fields come from? ---"
grep -rn "trend_acceleration\|narrative_velocity\|whale_pressure\|spoofing_probability\|chain_truth\|sector_growth" scripts/ --include=*.py 2>/dev/null | head -25

hdr "BUG 2: calibration_log.csv — schema corruption"
$PY - <<'PY'
import csv, pathlib
rows = list(csv.DictReader(pathlib.Path("calibration_log.csv").open()))
print(f"  total rows: {len(rows)}")
print(f"  header: {list(rows[0].keys()) if rows else '?'}")
# find rows where sector or severity are numeric-looking
bad = []
for i, r in enumerate(rows):
    sec = str(r.get("sector",""))
    sev = str(r.get("severity",""))
    try:
        float(sec)
        bad.append((i, r))
    except:
        pass
print(f"  rows with numeric 'sector': {len(bad)}")
for i, r in bad[:5]:
    print(f"    row {i}: {dict(r)}")
# also check severity values
sev_vals = set(str(r.get("severity","")) for r in rows)
print(f"  distinct severity values: {sorted(sev_vals)[:15]}")
PY
echo
echo "  --- who writes to calibration_log.csv? ---"
grep -rn "calibration_log" scripts/ --include=*.py 2>/dev/null | head -15
grep -rn "calibration_log" . --include=*.py --include=*.js --exclude-dir=node_modules --exclude-dir=.git 2>/dev/null | head -15

hdr "BUG 3: analytics/core.json — dead tracking"
$PY - <<'PY'
import json, pathlib, datetime, os
p = pathlib.Path("analytics/core.json")
d = json.loads(p.read_text())
print(f"  size: {p.stat().st_size}B")
print(f"  modified: {datetime.datetime.fromtimestamp(p.stat().st_mtime)}")
print(f"  contents: {json.dumps(d, indent=2)[:600]}")
PY
echo
echo "  --- what consumes analytics? ---"
grep -rn "analytics" scripts/ --include=*.py 2>/dev/null | grep -v "product_diagnostic" | head -15

hdr "BUG 4: docs has 528 sectors, config has 416 active"
$PY - <<'PY'
import json, pathlib
d = json.loads(pathlib.Path("docs/latest.json").read_text())
sectors = d.get("sectors", [])
active = json.loads(pathlib.Path("config/active_sectors.json").read_text())
active_ids = set()
if isinstance(active, list):
    active_ids = set(a if isinstance(a, str) else a.get("id") or a.get("name", "") for a in active)
print(f"  docs/latest.json sectors: {len(sectors)}")
print(f"  active_sectors.json:      {len(active_ids)}")
# sample sector identifiers from docs
doc_ids = set()
for s in sectors[:800]:
    if isinstance(s, dict):
        doc_ids.add(s.get("id") or s.get("name") or s.get("sector") or "")
    elif isinstance(s, str):
        doc_ids.add(s)
print(f"  doc sector ids sample: {sorted(list(doc_ids))[:10]}")
print(f"  active sample:         {sorted(list(active_ids))[:10]}")
extra = doc_ids - active_ids
missing = active_ids - doc_ids
print(f"  in docs not active: {len(extra)} (sample: {sorted(list(extra))[:5]})")
print(f"  in active not docs: {len(missing)} (sample: {sorted(list(missing))[:5]})")
PY

hdr "PIPELINE HEALTH: what updated today?"
find data docs -maxdepth 1 -type f -newermt "2027-01-01" 2>/dev/null | head -20
echo "  ---"
ls -la data/digest_history.json data/graph_snapshot.json data/self_correction.json 2>/dev/null
echo "  --- latest digest entry ---"
$PY - <<'PY'
import json, pathlib
try:
    d = json.loads(pathlib.Path("data/digest_history.json").read_text())
    if isinstance(d, list):
        print(f"  digest_history: list of {len(d)} entries")
        print(f"  newest entry keys: {list(d[-1].keys()) if d else '?'}")
        print(f"  newest entry: {json.dumps(d[-1])[:500]}")
    elif isinstance(d, dict):
        print(f"  digest_history: dict, keys={list(d.keys())[:8]}")
except Exception as e:
    print(f"  error: {e}")
PY
