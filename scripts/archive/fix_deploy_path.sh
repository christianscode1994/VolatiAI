#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

hdr "0. Show deploy.sh around the broken line"
sed -n '10,22p' deploy.sh

hdr "1. Patch the generator path"
$PY - <<'PY'
import pathlib
p = pathlib.Path("deploy.sh"); s = p.read_text()
old = "python3 scripts/generate-build-info.py"
new = "python3 ../../scripts/generate-build-info.py"
if old in s:
    s = s.replace(old, new)
    p.write_text(s)
    print("  ✓ patched: scripts/generate-build-info.py → ../../scripts/generate-build-info.py")
else:
    print("  pattern not found; inspect deploy.sh manually")
PY

hdr "2. Show patched section"
sed -n '10,22p' deploy.sh

hdr "3. Regenerate build-info.js from repo root (fixed-point check)"
$PY scripts/generate-build-info.py
LOCAL=$($PY -c "import sys; sys.path.insert(0,'scripts'); from release_authority_v109 import source_manifest; print(source_manifest()['sourceDigest'])")
echo "  local sourceDigest: $LOCAL"

hdr "4. Commit deploy.sh"
git add deploy.sh
if git diff --cached --quiet; then
  echo "  nothing to commit"
else
  git commit -m "fix(deploy): use relative path for generate-build-info.py inside worker dir"
  git pull --rebase origin main || true
  git push origin main || true
fi

hdr "5. Deploy"
./deploy.sh 2>&1 | tail -20

hdr "6. Verify deployed == local (curl)"
sleep 3
DEP=$(curl -sS -H 'Accept: application/json' \
  https://sector-slow.fourieranalys.workers.dev/.well-known/volatiai-build.json 2>/dev/null \
  | $PY -c "import json,sys; print(json.load(sys.stdin).get('sourceDigest',''))" 2>/dev/null || echo "?")
echo "  local:    $LOCAL"
echo "  deployed: $DEP"
if [ "$LOCAL" = "$DEP" ]; then
  echo "  ✓ ALIGNED"

  hdr "7. Regenerate G08 + run DAG"
  $PY scripts/g08_evidence_v114.py 2>&1 | tail -6
  G08=$(ls -t .volatiai-acceptance/g08-v114/*.json | head -1 | xargs -n1 basename | sed 's/\.json$//')
  echo "  G08 digest: $G08"
  VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$G08" $PY scripts/v111_evidence_dag.py >/tmp/v111out 2>&1 || true
  $PY - <<'PY'
import json, re, os
t = open("/tmp/v111out").read()
m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
if not m: print("  no artifact"); print(t[-800:]); raise SystemExit(1)
ap = m.group(1); ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
d = json.load(open(ap))
for k in ("semantic","runtime","hardening","baseline_comparison","worker_contracts","cryptographic_approval","deployment_identity"):
    v = d["evidence"].get(k, {})
    print(f"  {k:24s} {v.get('status','?'):10s} {str(v.get('reason',''))[:65]}")
print(f"\n  overall: {d.get('status')}  approved: {d.get('releaseApproved')}")
PY
else
  echo "  ✗ still mismatch"
fi
