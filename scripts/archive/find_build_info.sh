#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
hdr() { echo; echo "=== $* ==="; }

hdr "1. Worker source for the endpoint"
grep -rn "volatiai-build\|sourceDigest\|workerName" workers/sector-slow/src/ 2>/dev/null | head -30

hdr "2. All worker paths (excluding node_modules)"
grep -rn "volatiai-build" workers/ --include="*.js" --include="*.mjs" --include="*.ts" --include="*.toml" --include="*.json" --exclude-dir=node_modules 2>/dev/null | head -20

hdr "3. wrangler.toml for sector-slow"
cat workers/sector-slow/wrangler.toml

hdr "4. Check live endpoint headers + body"
curl -sS -D - https://sector-slow.fourieranalys.workers.dev/.well-known/volatiai-build.json 2>&1 | head -30

hdr "5. Check if there's a KV entry with the build info"
cd workers/sector-slow
npx wrangler kv key list --namespace-id 5a2afb46033e49dc8d2ddefac347ddb5 --remote 2>&1 | head -30 || true
cd "$(git rev-parse --show-toplevel)"

hdr "6. Does deploy.sh touch build-info?"
grep -n "build.info\|build_info\|volatiai-build\|sourceDigest" deploy.sh 2>/dev/null || echo "  no match in deploy.sh"

hdr "7. List all files modified in the last 24h in workers/"
find workers/sector-slow -type f -mtime -1 -not -path "*/node_modules/*" 2>/dev/null | head -20

hdr "8. Recent commits touching worker"
git log --oneline -5 -- workers/sector-slow/ 2>/dev/null
