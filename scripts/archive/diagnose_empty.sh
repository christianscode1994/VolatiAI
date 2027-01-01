#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
PY=python3
hdr() { echo; echo "=== $* ==="; }

hdr "1. What does the endpoint return NOW (cache-busting)?"
$PY - <<'PY'
import urllib.request, json, time
url = f"https://sector-slow.fourieranalys.workers.dev/.well-known/volatiai-build.json?cb={int(time.time())}"
req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
try:
    r = urllib.request.urlopen(req, timeout=15)
    body = r.read().decode("utf-8", errors="replace")
    print("HTTP", r.status)
    print("body:", body[:500])
    try:
        print("parsed:", json.loads(body))
    except Exception as e:
        print("NOT JSON:", e)
except urllib.error.HTTPError as e:
    print("HTTPError", e.code, e.read().decode("utf-8", errors="replace")[:300])
except Exception as e:
    print("ERROR:", type(e).__name__, e)
PY

hdr "2. Is build-info.js tracked in git?"
git ls-files workers/sector-slow/src/build-info.js | sed 's/^/  tracked: /'
echo "  --"; git check-ignore -v workers/sector-slow/src/build-info.js || echo "  (not ignored)"

hdr "3. Current build-info.js contents"
cat workers/sector-slow/src/build-info.js

hdr "4. .gitignore matching rules"
grep -n "build-info\|build_info" .gitignore workers/sector-slow/.gitignore 2>/dev/null || \
  grep -rn "build-info" .gitignore .git/info/exclude 2>/dev/null || echo "  no direct match; check parent patterns"
grep -nE "workers/sector-slow|build|\.js$" .gitignore 2>/dev/null | head -20

hdr "5. What does deploy.sh do? (build-info related)"
grep -n "build-info\|build_info\|SOURCE_DIGEST\|source_manifest\|wrangler" deploy.sh 2>/dev/null | head -40

hdr "6. Does deploy.sh regenerate build-info.js?"
grep -rn "build-info" scripts/deploy* scripts/*deploy* 2>/dev/null | head -10 || echo "  no deploy helpers reference build-info"

hdr "7. index.js handler for build-info"
sed -n '5210,5240p' workers/sector-slow/src/index.js

hdr "8. Commits between 13fe4dab and bc979639 touching workers/"
git log --oneline 13fe4dab..bc979639 -- workers/ | head -10
echo "  (if empty: no worker changes in the fast-forward)"
