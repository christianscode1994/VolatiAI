#!/usr/bin/env bash
set -u
cd "$(git rev-parse --show-toplevel)" || exit 2
PY="${PY:-python3}"
LOG="/tmp/v111-diag-$$"; mkdir -p "$LOG"

"$PY" - <<'PY' 2>&1 | tee "$LOG/report.txt"
import json, os, glob

files = sorted(glob.glob(".volatiai-acceptance/v111/*.json"),
               key=os.path.getmtime, reverse=True)
print(f"Found {len(files)} artifacts, newest 5:")
for f in files[:5]:
    print(f"  {f}")

if len(files) < 2:
    print("Need >=2 artifacts to compare"); raise SystemExit(1)

a1, a2 = files[1], files[0]
d1, d2 = json.load(open(a1)), json.load(open(a2))
print(f"\nold: {a1}")
print(f"new: {a2}")
print(f"\nsourceDigest old: {d1.get('sourceDigest')}")
print(f"sourceDigest new: {d2.get('sourceDigest')}")
print(f"same source: {d1.get('sourceDigest') == d2.get('sourceDigest')}")
print(f"artifactDigest old: {d1.get('artifactDigest')}")
print(f"artifactDigest new: {d2.get('artifactDigest')}")

print("\n=== DEEP DIFF (old vs new) ===")
def walk(a, b, path=""):
    if type(a) != type(b):
        print(f"TYPE {path}: {type(a).__name__} -> {type(b).__name__}"); return
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:   print(f"+ {path}.{k}: {str(b[k])[:160]}")
            elif k not in b: print(f"- {path}.{k}: {str(a[k])[:160]}")
            else:            walk(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list):
        for i in range(max(len(a), len(b))):
            if i >= len(a):   print(f"+ {path}[{i}]: {str(b[i])[:160]}")
            elif i >= len(b): print(f"- {path}[{i}]: {str(a[i])[:160]}")
            else:             walk(a[i], b[i], f"{path}[{i}]")
    elif a != b:
        print(f"~ {path}:\n    old: {str(a)[:200]}\n    new: {str(b)[:200]}")
walk(d1, d2)

print("\n=== EVIDENCE KEYS (old) ===")
for k, v in d1.get("evidence", {}).items():
    st = v.get("status") if isinstance(v, dict) else v
    print(f"  {k}: {st}")

print("\n=== SEMANTIC BLOCK (old) ===")
print(json.dumps(d1.get("evidence", {}).get("semantic"), indent=2)[:3000])

print("\n=== RUNTIME BLOCK (old) ===")
print(json.dumps(d1.get("evidence", {}).get("runtime"), indent=2)[:3000])

print("\n=== DEPLOYMENT_IDENTITY (old) ===")
print(json.dumps(d1.get("evidence", {}).get("deployment_identity"), indent=2)[:2000])

print("\n=== FULL ARTIFACT (old) ===")
print(json.dumps(d1, indent=2)[:4000])
PY

echo
echo "=== Where the runtime reportDigest is produced ==="
grep -nE "runtime|reportDigest|report_path|reportPath" scripts/v111_evidence_dag.py | head -40

echo
echo "=== Look for separate report files referenced by artifacts ==="
"$PY" - <<'PY'
import json, glob, os
files = sorted(glob.glob(".volatiai-acceptance/v111/*.json"),
               key=os.path.getmtime, reverse=True)
if files:
    d = json.load(open(files[0]))
    for k, v in d.get("evidence", {}).items():
        if isinstance(v, dict):
            for f in ("reportPath", "report", "path", "artifactPath"):
                if f in v:
                    print(f"{k}.{f} = {v[f]}  exists={os.path.exists(str(v[f]))}")
PY

echo
echo "=== Verifier search ==="
find . -name "verify_signature.py" -not -path "./.git/*" 2>/dev/null
find . -iname "*signature*" -not -path "./.git/*" 2>/dev/null | head
grep -rn "verify_signature\|ed25519\|Ed25519" scripts/ workers/ 2>/dev/null | head -10

echo
echo "=== Recent commits ==="
git log --oneline -5

echo
echo "Logs: $LOG"
