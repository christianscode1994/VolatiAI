#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2

mkdir -p scripts/archive
count=0
for f in \
  solve_v111.sh fix_v111.sh fix_v111_v2.sh next_v111.sh diag_v111.sh \
  solve_all.sh fix_now.sh finalize_v111.sh \
  post_deploy_verify.sh close_deploy_gap.sh find_build_info.sh \
  diagnose_empty.sh fix_build_info_chain.sh fix_deploy_path.sh \
  wire_verifier.sh confirm_deploy_gap.sh finalize_deploy.sh; do
  [ -f "scripts/$f" ] || continue
  if git ls-files --error-unmatch "scripts/$f" >/dev/null 2>&1; then
    git mv "scripts/$f" "scripts/archive/$f" 2>/dev/null || mv "scripts/$f" "scripts/archive/$f"
  else
    mv "scripts/$f" "scripts/archive/$f"
  fi
  count=$((count + 1))
done
echo "archived: $count files"
echo "remaining in scripts/:"
ls scripts/*.sh scripts/*.py 2>/dev/null | xargs -n1 basename | head -30
