#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

pkill -f "wrangler deploy" 2>/dev/null && echo "killed stuck wrangler" || true

sd() { $PY -c "import sys; sys.path.insert(0,'scripts'); from release_authority_v109 import source_manifest; print(source_manifest()['sourceDigest'])"; }

patch_bi() {
  $PY - "$1" "$2" <<'PY'
import sys, datetime, re
path, digest = sys.argv[1], sys.argv[2]
src = open(path).read()
ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
src = re.sub(r'sourceDigest\s*:\s*"[a-f0-9]{64}"', f'sourceDigest: "{digest}"', src)
src = re.sub(r'buildTime\s*:\s*"[^"]+"', f'buildTime: "{ts}"', src)
open(path, "w").write(src)
PY
}

BI="workers/sector-slow/src/build-info.js"
[ -f "$BI" ] || { echo "$BI missing"; exit 1; }
cp "$BI" "$BI.bak"

hdr "1. Current state"
L0=$(sd); echo "  sourceDigest: $L0"

hdr "2. Patch build-info.js → does digest change?"
patch_bi "$BI" "$L0"
L1=$(sd); echo "  after patch:  $L1"

if [ "$L0" = "$L1" ]; then
  echo "  ✓ build-info.js NOT in source_manifest (fixed point achieved)"
else
  echo "  ⚠ build-info.js IS in source_manifest — chicken-and-egg"
  echo
  echo "  source_manifest implementation:"
  grep -n "def source_manifest" scripts/release_authority_v109.py | head -3
  LN=$(grep -n 'def source_manifest' scripts/release_authority_v109.py | head -1 | cut -d: -f1)
  sed -n "${LN},$((LN+50))p" scripts/release_authority_v109.py
  echo
  echo "  FIX: exclude workers/sector-slow/src/build-info.js from source_manifest,"
  echo "  re-run this script. (build-info.js is a CLAIM about the hash — not input"
  echo "  to the hash. Same for evidence_manifest.json if it's included.)"
  cp "$BI.bak" "$BI"
  exit 1
fi

hdr "3. Commit build-info.js"
git add "$BI"
git diff --cached --stat
if git diff --cached --quiet; then echo "  (nothing to commit)"; else
  git commit -m "fix(build-info): sync sourceDigest with current source"
fi
git pull --rebase origin main || true
git push origin main || true

hdr "4. Deploy via ./deploy.sh (correct entry point — NOT wrangler from root)"
./deploy.sh 2>&1 | tail -15

hdr "5. Verify deployed matches local"
sleep 5
DEP=$($PY -c "import urllib.request,json; print(json.load(urllib.request.urlopen('https://sector-slow.fourieranalys.workers.dev/.well-known/volatiai-build.json')).get('sourceDigest',''))" 2>/dev/null || echo "")
L2=$(sd)
echo "  local:    $L2"
echo "  deployed: $DEP"
if [ "$L2" = "$DEP" ]; then echo "  ✓ ALIGNED"
else
  echo "  ✗ MISMATCH after deploy"
  echo "  Deploy likely rewrote evidence_manifest.json (which is in source_manifest)"
  echo "  or build-info.js itself. Check: git diff $BI ; git status"
  exit 1
fi

hdr "6. Regenerate G08"
$PY scripts/g08_evidence_v114.py 2>&1 | tail -6

hdr "7. Run DAG"
DIGEST=$(ls -t .volatiai-acceptance/g08-v114/*.json | head -1 | xargs -n1 basename | sed 's/\.json$//')
echo "  G08 digest: $DIGEST"
VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$DIGEST" $PY scripts/v111_evidence_dag.py >/tmp/v111out 2>&1 || true
$PY - <<'PY'
import json, re, os
t = open("/tmp/v111out").read()
m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
if not m: print("  no artifact"); print(t[-800:]); raise SystemExit(1)
ap = m.group(1); ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
d = json.load(open(ap))
for k in ("semantic","runtime","hardening","baseline_comparison","worker_contracts","cryptographic_approval","deployment_identity"):
    v = d["evidence"].get(k, {})
    print(f"  {k:24s} {v.get('status','?'):10s} {str(v.get('reason',''))[:70]}")
print(f"\n  overall: {d.get('status')}  approved: {d.get('releaseApproved')}")
PY
