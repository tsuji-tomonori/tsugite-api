#!/usr/bin/env bash
# 版を固定した配布物を検証専用のディレクトリに展開する。
set -euo pipefail
base=${BASE_SHA:?}
directory=tests/formal/proofs
if git cat-file -e "$base:$directory/verify.py" 2>/dev/null; then
    git diff --exit-code "$base" HEAD -- "$directory/verify.py" "$directory/Audit.lean" "$directory/check.sh" "$directory/challenges.py"
fi

work=$(mktemp -d)
lean=lean-4.30.0-linux
curl --fail --location --silent --show-error --retry 3 --output "$work/$lean.tar.zst" \
  "https://github.com/leanprover/lean4/releases/download/v4.30.0/$lean.tar.zst"
echo "4dad74141c2c119ca1aa626656be83b8e14238afba97271fd7bf1eb3f081b319  $work/$lean.tar.zst" | sha256sum -c -
tar --zstd -xf "$work/$lean.tar.zst" -C "$work"
export PATH="$work/$lean/bin:$PATH" LEAN_SYSROOT="$work/$lean"
export LEAN4LEAN="$work/lean4lean" LEAN_NUM_THREADS=2
git init -q "$LEAN4LEAN"
git -C "$LEAN4LEAN" fetch --depth 1 https://github.com/digama0/lean4lean.git 54a532a1e33e2de95efae8f24f4523df697e6880
git -C "$LEAN4LEAN" checkout --detach FETCH_HEAD
(cd "$LEAN4LEAN" && lake build Main)
python3 -m tests.formal.proofs.challenges
python3 -m tests.formal.proofs.verify --base "$base" --output artifacts/formal/proofs.json
if [[ -n ${GITHUB_ENV:-} ]]; then
    printf 'LEAN4LEAN=%s\nLEAN_SYSROOT=%s\n' "$LEAN4LEAN" "$LEAN_SYSROOT" >> "$GITHUB_ENV"
    echo "$work/$lean/bin" >> "$GITHUB_PATH"
fi
