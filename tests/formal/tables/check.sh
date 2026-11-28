#!/usr/bin/env bash
# テーブルごとに作業場所を分け、不変条件と検査ログを対応付ける。
set -euo pipefail
root=$(git rev-parse --show-toplevel)
quint="$root/tests/formal/node_modules/.bin/quint"
out="$root/artifacts/formal/tables"
for spec in "$root"/tests/formal/tables/*.qnt; do
    table=$(basename "$spec" .qnt)
    mkdir -p "$out/$table"
    if ! (
        cd "$out/$table" &&
        "$quint" test "$spec" --backend=typescript --seed=1 &&
        "$quint" verify "$spec" --backend=tlc --invariant=safe
    ) > "$out/$table.log" 2>&1; then
        cat "$out/$table.log"
        exit 1
    fi
done
