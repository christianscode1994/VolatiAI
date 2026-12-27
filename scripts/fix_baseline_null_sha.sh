#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

# Find every module defining verify_release_baseline (there may be >1)
mapfile -t FILES < <(grep -rlE '^def verify_release_baseline\b' \
  --include='*.py' \
  --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv --exclude-dir=llama.cpp \
  . || true)

if [ "${#FILES[@]}" -eq 0 ]; then
  echo "!! verify_release_baseline not found anywhere" >&2
  exit 1
fi

echo "==> Defining files:"
printf '  %s\n' "${FILES[@]}"

for f in "${FILES[@]}"; do
  echo
  echo "================ $f ================"
  line=$(grep -nE '^def verify_release_baseline\b' "$f" | head -1 | cut -d: -f1)
  sed -n "${line},$((line+45))p" "$f"
done

echo
echo "==> Any git/subprocess calls near the function:"
for f in "${FILES[@]}"; do
  grep -nE 'subprocess|git[^a-z]|metadata\.json|:data/metadata' "$f" | head -25 || true
done
