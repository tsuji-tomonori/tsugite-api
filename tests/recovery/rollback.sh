#!/usr/bin/env bash
# 現行の契約テストを比較元の実装・依存関係で実行する。
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
reports="$root/artifacts/formal/tables"
mkdir -p "$reports"
backend=(packages/backend/tests/test_integrations.py::test_sample_gateway_signed_forwarding
         packages/backend/tests/test_gateway_event.py::test_gateway_authorizer_rechecks_each_invocation)
auth=(packages/api-auth/tests/test_authorizer.py)
worker=(packages/backend/tests/test_chat_jobs.py)
models=(packages/model/tests/test_model_workers.py)
samples=(packages/sample_api/tests/test_stock_lambda.py packages/sample_api/tests/test_http_contract.py)

contracts() (
    cd "$1"
    label=$2
    shift 2
    files=()
    for node in "$@"; do files+=("${node%%::*}"); done
    git -C "$root" archive HEAD -- "${files[@]}" ':(glob)packages/*/tests/conftest.py' \
        tests/support docs/generated/sample-api | tar -x
    uv run --locked --all-packages python -m pytest -q "$@" --junitxml="$reports/rollback-$label.xml"
    python3 - "$reports/rollback-$label.xml" <<'PY'
import sys
from xml.etree import ElementTree
cases = ElementTree.parse(sys.argv[1]).findall(".//testcase")
if not cases or any(case.find("skipped") is not None for case in cases):
    sys.exit("切り戻し契約に未実行のテストがあります")
PY
)

contracts "${RECOVERY_BASE_DIR:?}" base "${backend[@]}" "${auth[@]}" "${worker[@]}" "${models[@]}" "${samples[@]}"

# 固定中の通常配備と固定解除でも、元の公開版を含めて検証する。
before='{}'
if git cat-file -e "$RECOVERY_BASE_SHA:deploy/rollback.json"; then
    before=$(git show "$RECOVERY_BASE_SHA:deploy/rollback.json")
fi
after=$(cat deploy/rollback.json)
release=$(jq -ncer --argjson old "$before" --argjson new "$after" '
    if ($old != {} and $new != {} and $old != $new) then error("先に固定を解除してください")
    else ($old + $new) end
    | if . == {} then "follow"
      elif type == "object" and length == 1 then to_entries[0] | "\(.key)/v\(.value)"
      else error("1関数だけ指定してください") end')
[[ "$release" != follow ]] || exit 0
[[ "$release" =~ ^(backend|api-auth|chat-worker|decision|tool|generate|sample-(sandbox|staging|production))/v[1-9][0-9]*$ ]]
tag="refs/tags/lambda/$release"
git merge-base --is-ancestor "$tag" "$RECOVERY_BASE_SHA"
# 配備先の認証・権限・環境設定・モデル資材の変更をまたぐ固定は受け付けない。
git diff --exit-code "$tag" HEAD -- packages/infra/src deploy/config packages/model/src/manifest.json \
    ':(exclude)packages/infra/src/components/releases.py'
candidate=$(mktemp -d)
git worktree add --detach "$candidate" "$tag"
trap 'git worktree remove --force "$candidate"' EXIT
case "${release%/*}" in
    backend)
        (cd "$candidate" && uv run --locked --all-packages python packages/tools/packaging/build_frontend.py)
        RECOVERY_BASE_DIR="$candidate" uv run --locked --all-packages pytest -q \
            tests/recovery/test_versions.py::test_old_server --junitxml="$reports/rollback-database.xml"
        nodes=("${backend[@]}") ;;
    api-auth) nodes=("${auth[@]}" "${backend[1]}") ;;
    chat-worker) nodes=("${worker[@]}") ;;
    decision|tool|generate) nodes=("${models[@]}") ;;
    sample-*) nodes=("${samples[@]}") ;;
esac
contracts "$candidate" pinned "${nodes[@]}"
