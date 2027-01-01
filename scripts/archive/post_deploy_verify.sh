#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3

hdr() { echo; echo "=== $* ==="; }

hdr "1. Regenerate G08 for POST-DEPLOY source"
$PY scripts/g08_evidence_v114.py 2>&1 | tail -12

hdr "2. Pick newest G08 artifact"
DIGEST="$($PY - <<'PY'
import json, glob, os
files = sorted(glob.glob(".volatiai-acceptance/g08-v114/*.json"),
               key=os.path.getmtime, reverse=True)
if files:
    print(os.path.basename(files[0])[:-5])
PY
)"
echo "digest: $DIGEST"
[ -z "$DIGEST" ] && { echo "no G08"; exit 1; }

hdr "3. Show what the new G08 records"
$PY - "$DIGEST" <<'PY'
import json, sys
d = json.load(open(f".volatiai-acceptance/g08-v114/{sys.argv[1]}.json"))
for k in ("localSourceDigest", "deployedSourceDigest",
          "runtimeSourceClaimMatches", "deploymentMetadataVerified",
          "cryptographicArtifactIdentityVerified", "releaseApproved"):
    print(f"  {k}: {d.get(k)}")
rt = d.get("runtimeEvidence") or {}
if isinstance(rt, dict):
    print(f"  runtimeEvidence.status: {rt.get('status')}")
    for k in ("localSourceDigest", "deployedSourceDigest"):
        if k in rt: print(f"  runtimeEvidence.{k}: {rt[k]}")
PY

hdr "4. Run DAG with new G08"
VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$DIGEST" $PY scripts/v111_evidence_dag.py >/tmp/post.out 2>&1 || true

hdr "5. Final gate state"
$PY - <<'PY'
import json, re, os
t = open("/tmp/post.out").read()
m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
if not m:
    print("NO artifact"); print("\n".join(t.splitlines()[-25:])); raise SystemExit(1)
ap = m.group(1); ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
d = json.load(open(ap))
for k in ("semantic","runtime","hardening","baseline_comparison",
          "worker_contracts","cryptographic_approval","deployment_identity"):
    v = d["evidence"].get(k, {})
    print(f"  {k:24s} {v.get('status','?'):10s} {str(v.get('reason',''))[:70]}")
print(f"\n  overall: {d.get('status')}  approved: {d.get('releaseApproved')}")
PY
