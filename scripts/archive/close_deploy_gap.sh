#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

hdr "0. Locate build-info file in Worker assets"
BI=$(find workers/sector-slow -name "volatiai-build.json" -not -path "*/node_modules/*" 2>/dev/null | head -1)
[ -z "$BI" ] && BI=$(find . -name "volatiai-build.json" -not -path "*/node_modules/*" -not -path "./.git/*" 2>/dev/null | head -1)
echo "  file: ${BI:-NOT FOUND}"
[ -z "$BI" ] && { echo "cannot proceed"; exit 1; }
echo "  before:"; sed 's/^/    /' "$BI"

hdr "1. Current state"
LOCAL=$($PY -c "import sys; sys.path.insert(0,'scripts'); from release_authority_v109 import source_manifest; print(source_manifest()['sourceDigest'])")
DEPLOYED=$(curl -fsS https://sector-slow.fourieranalys.workers.dev/.well-known/volatiai-build.json 2>/dev/null | $PY -c "import json,sys; print(json.load(sys.stdin).get('sourceDigest',''))" 2>/dev/null || echo "?")
echo "  local:    $LOCAL"
echo "  deployed: $DEPLOYED"
[ "$LOCAL" = "$DEPLOYED" ] && echo "  ALREADY ALIGNED" || echo "  MISMATCH — will regenerate"

hdr "2. Regenerate build-info from current source"
$PY - "$BI" <<'PY'
import sys, json, datetime
sys.path.insert(0, "scripts")
from release_authority_v109 import source_manifest
info = {
    "buildTime": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "sourceDigest": source_manifest()["sourceDigest"],
    "workerName": "sector-slow",
}
open(sys.argv[1], "w").write(json.dumps(info, indent=2))
print(json.dumps(info, indent=2))
PY

hdr "3. Did writing build-info change source?"
LOCAL2=$($PY -c "import sys; sys.path.insert(0,'scripts'); from release_authority_v109 import source_manifest; print(source_manifest()['sourceDigest'])")
echo "  before write: $LOCAL"
echo "  after write:  $LOCAL2"
[ "$LOCAL" = "$LOCAL2" ] && echo "  stable (excluded from manifest — good)" || echo "  DRIFTED (build-info IS in manifest — see note at end)"

hdr "4. Commit (git discipline)"
git add -A
git status --short | head -5
git commit -m "fix(build-info): align sourceDigest to current tree" || echo "  (nothing to commit)"
git pull --rebase origin main || true
git push origin main || true

hdr "5. Deploy"
./deploy.sh 2>&1 | tail -25 || true

hdr "6. Verify deployed matches local"
LOCAL3=$($PY -c "import sys; sys.path.insert(0,'scripts'); from release_authority_v109 import source_manifest; print(source_manifest()['sourceDigest'])")
DEPLOYED2=$(curl -fsS https://sector-slow.fourieranalys.workers.dev/.well-known/volatiai-build.json 2>/dev/null | $PY -c "import json,sys; print(json.load(sys.stdin).get('sourceDigest',''))" 2>/dev/null || echo "?")
echo "  local:    $LOCAL3"
echo "  deployed: $DEPLOYED2"
if [ "$LOCAL3" = "$DEPLOYED2" ]; then
    echo "  ✓ ALIGNED"
    hdr "7. Regenerate G08 and run DAG"
    $PY scripts/g08_evidence_v114.py 2>&1 | tail -6
    DIGEST=$(ls -t .volatiai-acceptance/g08-v114/*.json | head -1 | xargs -n1 basename | sed 's/\.json$//')
    echo "  G08 digest: $DIGEST"
    VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$DIGEST" $PY scripts/v111_evidence_dag.py >/tmp/v111out 2>&1 || true
    $PY - <<'PY'
import json, re, os
t = open("/tmp/v111out").read()
m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
if not m: print("no artifact"); print(t[-800:]); raise SystemExit(1)
ap = m.group(1); ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
d = json.load(open(ap))
for k in ("semantic","runtime","hardening","baseline_comparison","worker_contracts","cryptographic_approval","deployment_identity"):
    v = d["evidence"].get(k, {})
    print(f"  {k:24s} {v.get('status','?'):10s} {str(v.get('reason',''))[:65]}")
print(f"\n  overall: {d.get('status')}  approved: {d.get('releaseApproved')}")
PY
else
    echo "  ✗ still mismatch"
    echo "  deploy.sh probably rewrites evidence_manifest.json which IS in source_manifest —"
    echo "  that means every deploy drifts the digest. Fix: exclude evidence_manifest.json"
    echo "  from source_manifest, OR regenerate build-info INSIDE deploy.sh after manifest write."
fi
