#!/usr/bin/env bash
# 比較元の配布物と依存関係をその版から構築して、全障害ケースを実行する。
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
export RECOVERY_BASE_DIR
RECOVERY_BASE_DIR=$(mktemp -d)
git worktree add --detach "$RECOVERY_BASE_DIR" "${RECOVERY_BASE_SHA:?}"
trap 'git worktree remove --force "$RECOVERY_BASE_DIR"' EXIT
(cd "$RECOVERY_BASE_DIR" && uv run --locked --all-packages python packages/tools/packaging/build_frontend.py)
uv run --locked --all-packages python packages/tools/packaging/build_frontend.py
uv run --locked --all-packages python -m tests.recovery.verify
uv run --locked --all-packages python -m pytest -q tests/recovery --junitxml=artifacts/formal/tables/recovery.xml
uv run --locked --all-packages python -m tests.recovery.verify --report artifacts/formal/tables/recovery.xml
uv run --locked --all-packages python -m tests.recovery.interleaving_evidence artifacts/formal/tables/recovery.xml artifacts/formal/tables/interleavings.json
uv run --locked --all-packages python -m tests.recovery.release_evidence artifacts/formal/tables/recovery.xml artifacts/formal/tables/releasepair.json
uv run --locked --all-packages python -m pytest -q tests/architecture/core/test_recovery_contracts.py
bash tests/recovery/rollback.sh
