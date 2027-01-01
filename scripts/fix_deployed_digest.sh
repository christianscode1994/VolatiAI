#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

hdr "1. What is inside runtimeEvidence.response?"
$PY - <<'PY'
import json, glob, os
files = sorted(glob.glob(".volatiai-acceptance/g08-v114/*.json"),
               key=os.path.getmtime, reverse=True)
if not files:
    print("no artifacts"); raise SystemExit
d = json.load(open(files[0]))
rt = d.get("runtimeEvidence") or {}
print("url:", rt.get("url"))
print("httpStatus:", rt.get("httpStatus"))
resp = rt.get("response")
if isinstance(resp, str):
    try:
        resp = json.loads(resp)
    except Exception:
        pass
print("response type:", type(resp).__name__)
if isinstance(resp, dict):
    print("response keys:", sorted(resp.keys()))
    for k in resp:
        v = resp[k]
        if isinstance(v, str) and len(v) > 80:
            print(f"  {k}: {v[:80]}...")
        else:
            print(f"  {k}: {v}")
else:
    print("raw response:", str(resp)[:300])
PY

hdr "2. Query the Worker's /build-info directly"
$PY - <<'PY'
import urllib.request, json
urls = [
    "https://sector-slow.fourieranalys.workers.dev/build-info",
    "https://sector-slow.fourieranalys.workers.dev/__build-info",
    "https://sector-slow.fourieranalys.workers.dev/build",
    "https://sector-slow.fourieranalys.workers.dev/health",
]
for u in urls:
    try:
        with urllib.request.urlopen(u, timeout=10) as r:
            body = r.read().decode("utf-8", errors="replace")
            print(f"\n{u}  [HTTP {r.status}]")
            try:
                d = json.loads(body)
                print(json.dumps(d, indent=2)[:800])
            except Exception:
                print(body[:400])
    except Exception as e:
        print(f"{u}  ERROR: {type(e).__name__}: {e}")
PY

hdr "3. Find build-info in the Worker source"
grep -rn "build-info\|buildInfo\|sourceDigest\|deployedSource" workers/ 2>/dev/null | head -20

hdr "4. Show verify_runtime in g08_evidence_v114.py"
$PY - <<'PY'
import re
src = open("scripts/g08_evidence_v114.py").read()
m = re.search(r"^def verify_runtime.*?(?=^def |\Z)", src, re.S | re.M)
if m:
    print(m.group(0)[:2000])
else:
    print("verify_runtime not found; functions:")
    for n in re.findall(r"^def (\w+)", src, re.M):
        print(" ", n)
PY

hdr "5. Show generator call that fetches deployment evidence"
grep -n "runtimeEvidence\|urllib\|requests\|fetch\|httpStatus\|deployed" scripts/g08_evidence_v114.py | head -30

hdr "6. Check DAG consume_g08_evidence verify_runtime call"
$PY - <<'PY'
import re
src = open("scripts/v111_evidence_dag.py").read()
m = re.search(r"def consume_g08_evidence.*?(?=^def |\Z)", src, re.S | re.M)
if m:
    body = m.group(0)
    # just show the verify_runtime call region
    i = body.find("verify_runtime")
    print(body[max(0, i-200):i+800] if i >= 0 else body[:800])
PY
