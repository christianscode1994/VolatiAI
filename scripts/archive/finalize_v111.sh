#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

hdr "1. Regenerate G08 for CURRENT source (after all patches)"
$PY scripts/g08_evidence_v114.py 2>&1 | tail -8

hdr "2. Find G08 digest matching current source"
DIGEST="$($PY - <<'PY'
import json, glob, os, sys
sys.path.insert(0, "scripts")
from release_authority_v109 import source_manifest
cur = source_manifest()["sourceDigest"]
print(f"current source: {cur[:16]}...", file=sys.stderr)
matches = []
for f in sorted(glob.glob(".volatiai-acceptance/g08-v114/*.json"),
                key=os.path.getmtime, reverse=True):
    d = json.load(open(f))
    if d.get("localSourceDigest") == cur:
        matches.append(f)
        break
if matches:
    print(os.path.basename(matches[0])[:-5])
PY
)"
echo "digest: $DIGEST"
[ -z "$DIGEST" ] && { echo "NO MATCH — abort"; exit 1; }

hdr "3. Run DAG with matching digest"
VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$DIGEST" $PY scripts/v111_evidence_dag.py >/tmp/final2.out 2>&1 || true

hdr "4. Final gate state"
$PY - <<'PY'
import json, re, os
t = open("/tmp/final2.out").read()
m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
if not m:
    print("NO artifact — tail:"); print("\n".join(t.splitlines()[-20:])); raise SystemExit(1)
ap = m.group(1); ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
d = json.load(open(ap))
order = ["semantic","runtime","hardening","baseline_comparison","worker_contracts","cryptographic_approval","deployment_identity"]
for k in order:
    v = d["evidence"].get(k, {})
    st = v.get("status", "?")
    rsn = str(v.get("reason", ""))[:70]
    print(f"  {k:24s} {st:10s} {rsn}")
print(f"\n  overall: {d.get('status')}  releaseApproved: {d.get('releaseApproved')}")
PY
