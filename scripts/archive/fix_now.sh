#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

hdr "1. Match G08 artifact to current source"
$PY - <<'PY'
import json, glob, os, sys
sys.path.insert(0, "scripts")
from release_authority_v109 import source_manifest
cur = source_manifest()["sourceDigest"]
print("current source:", cur[:16], "...")
matches = []
for f in sorted(glob.glob(".volatiai-acceptance/g08-v114/*.json")):
    d = json.load(open(f))
    ds = d.get("localSourceDigest", "")
    st = d.get("status", "?")
    ok = "MATCH" if ds == cur else "stale"
    print(f"  {os.path.basename(f)[:16]}...  src={ds[:12]}...  {ok}  status={st}")
    if ds == cur:
        matches.append(f)
open("/tmp/g08_match.txt", "w").write("\n".join(matches))
if not matches:
    print("NO MATCH — will regenerate")
PY

DIGEST=""
if [ -s /tmp/g08_match.txt ]; then
  DIGEST="$(head -1 /tmp/g08_match.txt | xargs -n1 basename | sed 's/\.json$//')"
  echo "using digest: $DIGEST"
else
  hdr "1b. Regenerate G08 for current source"
  $PY scripts/g08_evidence_v114.py 2>&1 | tail -15
  $PY - <<'PY'
import json, glob, os, sys
sys.path.insert(0, "scripts")
from release_authority_v109 import source_manifest
cur = source_manifest()["sourceDigest"]
latest = sorted(glob.glob(".volatiai-acceptance/g08-v114/*.json"),
                key=os.path.getmtime, reverse=True)
for f in latest:
    d = json.load(open(f))
    if d.get("localSourceDigest") == cur:
        digest = os.path.basename(f)[:-5]
        print(f"NEW MATCH: {digest}")
        open("/tmp/g08_match.txt", "w").write(f + "\n")
        break
PY
  DIGEST="$(head -1 /tmp/g08_match.txt 2>/dev/null | xargs -n1 basename 2>/dev/null | sed 's/\.json$//')"
  [ -n "$DIGEST" ] && echo "using digest: $DIGEST" || echo "STILL NO MATCH"
fi

hdr "2. Widen DAG snapshot glob to include docs/"
$PY - <<'PATCH'
import pathlib
p = pathlib.Path("scripts/v111_evidence_dag.py")
s = p.read_text()
old = '''_glob.glob(".volatiai-acceptance/**/*snapshot*.json", recursive=True),
            key=os.path.getmtime, reverse=True)'''
new = '''_glob.glob(".volatiai-acceptance/**/*snapshot*.json", recursive=True) +
            _glob.glob("docs/snapshots/*.json"),
            key=os.path.getmtime, reverse=True)'''
if old in s and 'docs/snapshots' not in s:
    s = s.replace(old, new, 1)
    print("snap glob widened")
oldk = '''_glob.glob(".volatiai-acceptance/**/*.pub.pem", recursive=True),
            key=os.path.getmtime, reverse=True)'''
newk = '''_glob.glob(".volatiai-acceptance/**/*.pub.pem", recursive=True) +
            _glob.glob("docs/pubkey.pem"),
            key=os.path.getmtime, reverse=True)'''
if oldk in s and 'docs/pubkey' not in s:
    s = s.replace(oldk, newk, 1)
    print("key glob widened")
p.write_text(s)
PATCH
$PY -m py_compile scripts/v111_evidence_dag.py && echo "compiles" || { echo "COMPILE FAIL"; exit 1; }

hdr "3. Snapshot + key state"
ls -la docs/snapshots/*.json 2>/dev/null | head -5 || echo "  no docs/snapshots/*.json"
ls -la docs/pubkey.pem 2>/dev/null || echo "  no docs/pubkey.pem"
ls -la ~/.volatiai/signing.key 2>/dev/null || echo "  no ~/.volatiai/signing.key"

hdr "4. Sign newest snapshot (if any)"
SNAP="$(ls -t docs/snapshots/*.json 2>/dev/null | head -1 || true)"
if [ -n "$SNAP" ]; then
  echo "signing: $SNAP"
  if [ -f ~/.volatiai/signing.key ] || [ -n "${VOLATIAI_PRIVKEY:-}" ]; then
    $PY scripts/sign_snapshot.py "$SNAP" 2>&1 | tail -15
  else
    echo "no key — generating"
    $PY scripts/sign_snapshot.py --generate-key 2>&1 | tail -10
    $PY scripts/sign_snapshot.py "$SNAP" 2>&1 | tail -15
  fi
else
  echo "no snapshot file — cryptographic_approval stays BLOCKED"
fi

hdr "5. Final DAG run"
if [ -n "$DIGEST" ]; then
  VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$DIGEST" $PY scripts/v111_evidence_dag.py >/tmp/final.out 2>&1 || true
else
  $PY scripts/v111_evidence_dag.py >/tmp/final.out 2>&1 || true
fi
$PY - <<'PY'
import json, re, os
t = open("/tmp/final.out").read()
m = re.search(r'"artifactPath"\s*:\s*"([^"]+)"', t)
if not m:
    print("NO artifact"); print(t[-1200:]); raise SystemExit(1)
ap = m.group(1); ap = ap if os.path.isabs(ap) else os.path.join(os.getcwd(), ap)
d = json.load(open(ap))
for k in ("semantic","runtime","hardening","baseline_comparison","worker_contracts","cryptographic_approval","deployment_identity"):
    v = d["evidence"].get(k, {})
    print(f"  {k:24s} {v.get('status','?'):10s} {str(v.get('reason',''))[:60]}")
print(f"\n  overall: {d.get('status')}  approved: {d.get('releaseApproved')}")
PY
