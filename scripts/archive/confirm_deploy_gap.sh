#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3

echo "=== local source ==="
$PY -c "import sys; sys.path.insert(0,'scripts'); from release_authority_v109 import source_manifest; print(source_manifest()['sourceDigest'])"

echo
echo "=== deployed source (from latest G08 artifact) ==="
$PY - <<'PY'
import json, glob, os
files = sorted(glob.glob(".volatiai-acceptance/g08-v114/*.json"),
               key=os.path.getmtime, reverse=True)
if not files:
    print("no G08 artifacts"); raise SystemExit
d = json.load(open(files[0]))
for k in ("localSourceDigest", "deployedSourceDigest",
          "runtimeSourceClaimMatches", "deploymentMetadataVerified",
          "cryptographicArtifactIdentityVerified", "releaseApproved"):
    print(f"  {k}: {d.get(k)}")
rt = d.get("runtimeEvidence") or {}
if isinstance(rt, dict):
    print("  runtimeEvidence.status:", rt.get("status"))
    for k in ("localSourceDigest", "deployedSourceDigest"):
        if k in rt:
            print(f"  runtimeEvidence.{k}: {rt[k]}")
PY

echo
echo "=== wrangler deploy config ==="
ls -la workers/sector-slow/wrangler.* 2>/dev/null || ls -la wrangler*.jsonc deploy.sh 2>/dev/null || true

echo
echo "=== git status (before deploy — commit/pull/push required) ==="
git status --short | head -10
git log --oneline -3
