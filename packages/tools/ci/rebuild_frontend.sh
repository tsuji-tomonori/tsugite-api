#!/usr/bin/env bash
set -euo pipefail
if [[ -n "$(awk -F: 'NR>2 && $1 !~ /^[[:space:]]*lo$/ {print $1}' /proc/net/dev)" ]]; then
  echo '外部通信を切断したネットワーク名前空間で起動してください' >&2
  exit 1
fi
root=$(pwd)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
for build in first second; do
  mkdir -p "$scratch/$build/build"
  git archive HEAD | tar -x -C "$scratch/$build"
  cp -R build/vendor "$scratch/$build/build/vendor"
  (
    cd "$scratch/$build"
    uv sync --offline --locked --all-packages
    .venv/bin/python packages/tools/packaging/build_frontend.py --offline
  )
done
"$root/.venv/bin/python" packages/tools/packaging/build_frontend.py --compare \
  "$scratch/first/packages/frontend/dist" "$scratch/second/packages/frontend/dist"
