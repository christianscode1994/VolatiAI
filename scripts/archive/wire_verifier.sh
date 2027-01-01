#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
PY=python3

echo "=== 1. Verifier gate code (lines 290-360 of DAG) ==="
sed -n '290,360p' scripts/v111_evidence_dag.py

echo
echo "=== 2. verify_signature.py interface ==="
grep -nE "^def |^class |^if __name__" scripts/verify_signature.py | head -30
echo
echo "--- docstring / first 60 lines ---"
sed -n '1,60p' scripts/verify_signature.py

echo
echo "=== 3. Is there an existing G08 generator? ==="
ls -la scripts/g08*.py 2>/dev/null || echo "no g08_evidence*.py in scripts/"
find . -name "g08_evidence*.py" -not -path "./.git/*" 2>/dev/null
echo
echo "--- G08 acceptance dir ---"
ls -la .volatiai-acceptance/g08/ 2>/dev/null || echo "no .volatiai-acceptance/g08"
find . -path "*g08*" -name "*.json" -not -path "./.git/*" 2>/dev/null | head -10

echo
echo "=== 4. Where verify_signature is already imported elsewhere ==="
grep -rn "verify_signature\|from scripts.verify_signature\|import verify" scripts/*.py 2>/dev/null | grep -v verify_signature.py:

echo
echo "=== 5. semantic_acceptance_v105 interface (why BLOCKED) ==="
grep -nE "^def |BLOCKED|resource_measurements|observation_conformance" scripts/semantic_acceptance_v105.py | head -30

echo
echo "=== 6. Current DAG artifact — full evidence (latest) ==="
$PY - <<'PY'
import json, glob, os
files = sorted(glob.glob(".volatiai-acceptance/v111/*.json"),
               key=os.path.getmtime, reverse=True)
if files:
    d = json.load(open(files[0]))
    for k, v in d.get("evidence", {}).items():
        print(f"  {k}: {v.get('status')}  {v.get('reason','')}")
PY
