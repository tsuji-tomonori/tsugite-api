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
        tests/support packages/tools/testing/evidence_mask.py docs/generated/sample-api | tar -x
    # 比較元テストは作業ツリーへの上書き前のコミットから読み、既知の版別期待だけを合わせる。
    for file in "${files[@]}"; do
        if [[ "$file" == "${auth[0]}" ]]; then
            git show "HEAD:$file" | python3 "$root/tests/recovery/authorizer_contract.py" "$file"
        fi
    done
    uv run --locked --all-packages python -m pytest -q "$@" --junitxml="$reports/rollback-$label.xml"
    python3 - "$reports/rollback-$label.xml" <<'PY'
import sys
from xml.etree import ElementTree
cases = ElementTree.parse(sys.argv[1]).findall(".//testcase")
if not cases or any(case.find("skipped") is not None for case in cases):
    sys.exit("切り戻し契約に未実行のテストがあります")
PY
)

chat_pair() {
    local peer=$1 script="$root/tests/recovery/chat_event.py"
    local sender worker_dir
    for sender in "$peer" "$root"; do
        worker_dir="$peer"
        if [[ "$sender" == "$peer" ]]; then worker_dir="$root"; fi
        PYTHONPATH="$sender" CHAT_WORKER=test "$sender/.venv/bin/python" "$script" submit |
            PYTHONPATH="$worker_dir" "$worker_dir/.venv/bin/python" "$script" worker |
            PYTHONPATH="$sender" "$sender/.venv/bin/python" "$script" status
    done
}
contracts "${RECOVERY_BASE_DIR:?}" base "${backend[@]}" "${auth[@]}" "${worker[@]}" "${models[@]}" "${samples[@]}"

# 固定中の通常配備と固定解除でも、元の公開版を含めて検証する。
before='{}'
if git cat-file -e "$RECOVERY_BASE_SHA:deploy/rollback.json" 2>/dev/null; then
    before=$(git show "$RECOVERY_BASE_SHA:deploy/rollback.json")
fi
after=$(cat deploy/rollback.json)
release=$(jq -ncer --argjson old "$before" --argjson new "$after" '
    if ($old != {} and $new != {} and $old != $new) then error("先に固定を解除してください")
    else ($old + $new) end
    | if . == {} then "follow"
      elif type == "object" and length == 1 then to_entries[0] | "\(.key)/v\(.value)"
      else error("1関数だけ指定してください") end')
labels=(backend api-auth chat-worker decision tool generate sample-sandbox sample-staging sample-production)
candidate=$(mktemp -d)
git worktree add --detach "$candidate" "$RECOVERY_BASE_SHA"
trap 'git worktree remove --force "$candidate"' EXIT

# 公開元が同じ関数群は一つの作業ツリーと依存環境を再利用する。
declare -A checked
rehearse() {
    local label=$1 tag="refs/tags/lambda/$2" revision suite
    git merge-base --is-ancestor "$tag" "$RECOVERY_BASE_SHA"
    revision=$(git rev-parse "$tag^{commit}")
    suite=$label
    case "$label" in
        sample-*) suite=sample ;;
        decision|tool|generate) suite=model ;;
    esac
    echo "$label: $tag ($revision)"
    [[ -z "${checked[$revision/$suite]:-}" ]] || return 0
    git -C "$candidate" checkout --force --detach "$revision"
    case "$suite" in
        backend)
            (cd "$candidate" && uv sync --locked --all-packages)
            RECOVERY_BASE_DIR="$candidate" uv run --locked --all-packages pytest -q \
                tests/recovery/test_versions.py::test_old_server --junitxml="$reports/rollback-db-$revision.xml"
            nodes=("${backend[@]}") ;;
        api-auth) nodes=("${auth[@]}" "${backend[1]}") ;;
        chat-worker) nodes=("${worker[@]}") ;;
        model) nodes=("${models[@]}") ;;
        sample) nodes=("${samples[@]}") ;;
        *) echo "切り戻し対象外: $label" >&2; return 1 ;;
    esac
    contracts "$candidate" "$suite-$revision" "${nodes[@]}"
    if [[ "$suite" == backend || "$suite" == chat-worker ]]; then chat_pair "$candidate"; fi
    checked[$revision/$suite]=1
}

for label in "${labels[@]}"; do
    tag=$(git tag --merged "$RECOVERY_BASE_SHA" --sort=-v:refname -l "lambda/$label/v*" | sed -n '1p')
    [[ "$tag" =~ ^lambda/$label/v[1-9][0-9]*$ ]]
    rehearse "$label" "${tag#lambda/}"
done

[[ "$release" != follow ]] || exit 0
[[ "$release" =~ ^(backend|api-auth|chat-worker|decision|tool|generate|sample-(sandbox|staging|production))/v[1-9][0-9]*$ ]]
# 配備先の認証・権限・環境設定・モデル資材の変更をまたぐ固定は受け付けない。
git diff --exit-code "refs/tags/lambda/$release" HEAD -- packages/infra/src deploy/config packages/model/src/manifest.json \
    ':(exclude)packages/infra/src/components/releases.py'
rehearse "${release%/*}" "$release"
