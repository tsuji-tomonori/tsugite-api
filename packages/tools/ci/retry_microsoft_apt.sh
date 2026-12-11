#!/usr/bin/env bash
# GitHub ActionsのMicrosoft APT索引のHTTP 403に限り、同じ準備コマンドを一度再試行する。
set -euo pipefail

if [[ $# -eq 0 ]]; then
  echo "APTを使う準備コマンドを指定してください。" >&2
  exit 2
fi
if [[ ${GITHUB_ACTIONS:-} != true ]]; then
  exec "$@"
fi

log=$(mktemp)
trap 'rm -f -- "$log"' EXIT
if "$@" 2>&1 | tee "$log"; then
  exit 0
else
  status=$?
fi

# 失敗したテストの再試行ではない。公開済みのAPT索引取得エラーを確認して、準備だけをやり直す。
if ! grep -Eq '^E: Failed to fetch https://packages\.microsoft\.com/[^[:space:]]+/(InRelease|Release)[[:space:]]+403([[:space:]]|$)' "$log"; then
  exit "$status"
fi
echo "Microsoft APT配布元のHTTP 403を検出したため、準備コマンドを一度だけ再試行します。" >&2
"$@"
