#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

hdr "0. Discover resources"
echo "-- signed snapshots:"
find .volatiai-acceptance -name "*signed*.json" 2>/dev/null | head -5 || true
echo "-- pubkeys:"
find .volatiai-acceptance -name "*.pub.pem" 2>/dev/null | head -5 || true
echo "-- baseline:"
ls -la .volatiai-acceptance/resource_baseline.json 2>/dev/null || echo "  MISSING"
echo "-- g08 v114 artifacts:"
ls .volatiai-acceptance/g08-v114/*.json 2>/dev/null | head -5 || true
echo "-- sign_snapshot.py usage (first 30 lines):"
sed -n '1,30p' scripts/sign_snapshot.py 2>/dev/null || true

hdr "1. Patch DAG (idempotent)"
if grep -q "baseline_comparison from runtime" scripts/v111_evidence_dag.py 2>/dev/null; then
  echo "already patched"
else
  $PY - <<'PATCH'
import pathlib, sys
p = pathlib.Path("scripts/v111_evidence_dag.py")
s = p.read_text()
anchor = '''    for name in REQUIRED:
        if name not in evidence:
            evidence[name] = {
                "status": "BLOCKED",
                "reason": "Independent verifier unavailable",
            }
'''
if anchor not in s:
    print("ERROR: anchor not found"); sys.exit(1)
production = '''    # --- produce previously-stubbed gates ---
    try:
        _rt_report = raw.get("runtime") if isinstance(raw, dict) else None
    except NameError:
        _rt_report = None
    if not isinstance(_rt_report, dict):
        _rt_report = evidence.get("runtime") if isinstance(evidence.get("runtime"), dict) else {}
    _rt_checks = {}
    for _c in (_rt_report.get("checks") or []):
        if isinstance(_c, dict) and _c.get("name"):
            _rt_checks[_c["name"]] = _c

    _bc = _rt_checks.get("baseline_comparison")
    if _bc:
        _det = _bc.get("detail")
        evidence["baseline_comparison"] = {
            "status": _bc.get("status", "BLOCKED"),
            "reason": _det if isinstance(_det, str) else "baseline_comparison from runtime",
        }
    else:
        evidence["baseline_comparison"] = {
            "status": "BLOCKED",
            "reason": "baseline_comparison from runtime not found",
        }

    _oc = _rt_checks.get("observation_contracts")
    if _oc:
        _det = _oc.get("detail")
        _rsn = _det.get("reason", "") if isinstance(_det, dict) else (_det if isinstance(_det, str) else "")
        evidence["worker_contracts"] = {
            "status": _oc.get("status", "BLOCKED"),
            "reason": _rsn,
        }
    else:
        evidence["worker_contracts"] = {
            "status": "BLOCKED",
            "reason": "observation_contracts not found in runtime",
        }

    try:
        from verify_signature import verify_signed as _vs
        import glob as _glob
        _snaps = sorted(
            _glob.glob(".volatiai-acceptance/**/*signed*.json", recursive=True) +
            _glob.glob(".volatiai-acceptance/**/*snapshot*.json", recursive=True),
            key=os.path.getmtime, reverse=True)
        _keys = sorted(
            _glob.glob(".volatiai-acceptance/**/*.pub.pem", recursive=True),
            key=os.path.getmtime, reverse=True)
        if _snaps and _keys:
            _snap_obj = json.loads(pathlib.Path(_snaps[0]).read_text())
            _valid, _info = _vs(_snap_obj, pathlib.Path(_keys[0]).read_bytes())
            evidence["cryptographic_approval"] = {
                "status": "PASS" if _valid else "FAIL",
                "reason": _info if isinstance(_info, str) else "valid",
            }
        else:
            evidence["cryptographic_approval"] = {
                "status": "BLOCKED",
                "reason": "no signed snapshot+pubkey (snaps=%d, keys=%d)" % (len(_snaps), len(_keys)),
            }
    except Exception as _e:
        evidence["cryptographic_approval"] = {
            "status": "BLOCKED",
            "reason": "verifier error: %s: %s" % (type(_e).__name__, _e),
        }

''' + anchor
s = s.replace(anchor, production, 1)
p.write_text(s)
print("patched OK")
PATCH
  $PY -m py_compile scripts/v111_evidence_dag.py && echo "DAG compiles" || { echo "COMPILE FAILED"; exit 1; }
fi

hdr "2. Run DAG with G08 digest"
DIGEST=""
for f in .volatiai-acceptance/g08-v114/*.json; do
  [ -f "$f" ] || continue
  DIGEST="$(basename "$f" .json)"
  break
done
if [ -n "$DIGEST" ]; then
  echo "using G08 digest: $DIGEST"
  VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$DIGEST" $PY scripts/v111_evidence_dag.py >/tmp/so1.out 2>&1 || true
else
  echo "no G08 artifact; deployment_identity stays BLOCKED"
  $PY scripts/v111_evidence_dag.py >/tmp/so1.out 2>&1 || true
fi

hdr "3. Report"
$PY - <<'PY'
import json, re, os, sys
t = open("/tmp/so1.out").read()
m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
if not m:
    print("NO artifact. Last 30 lines:")
    print("\n".join(t.splitlines()[-30:]))
    sys.exit(1)
ap = m.group(1)
ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
d = json.load(open(ap))
order = ["semantic","runtime","hardening","baseline_comparison","worker_contracts","cryptographic_approval","deployment_identity"]
for k in order:
    v = d["evidence"].get(k, {})
    print("  %-24s %-10s %s" % (k, v.get("status","?"), str(v.get("reason",""))[:70]))
print()
print("  overall: %s  releaseApproved: %s" % (d.get("status"), d.get("releaseApproved")))
PY

hdr "4. Determinism re-check"
$PY scripts/v111_evidence_dag.py >/tmp/so2.out 2>&1 || true
$PY - <<'PY'
import json, re, os
def load(p):
    t = open(p).read()
    m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
    if not m: return None
    ap = m.group(1); ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
    return json.load(open(ap)) if os.path.exists(ap) else None
a, b = load("/tmp/so1.out"), load("/tmp/so2.out")
if a and b:
    ra, rb = a["evidence"]["runtime"], b["evidence"]["runtime"]
    print("digest1:", ra.get("reportDigest"))
    print("digest2:", rb.get("reportDigest"))
    print("DETERMINISTIC" if ra.get("reportDigest") == rb.get("reportDigest") else "DRIFT")
PY
