#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

F=volatiai_brief.py
if grep -q 'failure-class' "$F"; then
  echo "==> brief already has --failure-class"; exit 0
fi

# Just show where argparse adds arguments so the user can add one line
grep -nE 'add_argument\(|argparse|parser\.' "$F" | head -15
echo
echo "Add this near the other add_argument calls:"
cat <<'HINT'
    parser.add_argument("--failure-class", metavar="CLASS",
                        help="only show failed sectors with failure_detail.error_class == CLASS")
HINT
echo
echo "And after loading results, filter:"
cat <<'HINT'
    if args.failure_class:
        results = [r for r in results
                   if r.get("state") == "failed"
                   and (r.get("failure_detail") or {}).get("error_class") == args.failure_class]
HINT
