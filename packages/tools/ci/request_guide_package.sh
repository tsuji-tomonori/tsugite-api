#!/usr/bin/env bash
# 非公開の保存用リポジトリへ依頼だけを送り、そのコミットの検査結果を待つ。
set -euo pipefail
umask 077
test "$GITHUB_REPOSITORY" = tsuji-tomonori/tsugite-api
test "$GITHUB_REF" = refs/heads/main
test "$GITHUB_EVENT_NAME" = workflow_run
case "$SOURCE" in
  push)
    mode=archive
    if ! jq -e '.role | strings | length > 0' <<< "$REQUEST" > /dev/null; then
      echo "::error::保存用の読み取りロールがありません。配備環境の GUIDE_PACKAGE_REPOSITORY_ID を確認してください。"
      exit 1
    fi ;;
  schedule) mode=expire ;;
  *) exit 1 ;;
esac

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
printf '%s\n' "${GUIDE_PACKAGE_DISPATCH_KEY:?}" > "$work/key"
unset GUIDE_PACKAGE_DISPATCH_KEY
printf '%s\n' 'github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl' > "$work/hosts"
export GIT_SSH_COMMAND="ssh -F /dev/null -o BatchMode=yes -o IdentitiesOnly=yes -i '$work/key' -o StrictHostKeyChecking=yes -o UserKnownHostsFile='$work/hosts'"
git clone -q --depth=1 --single-branch --branch main git@github.com:tsuji-tomonori/tsugite-api-videos.git "$work/receiver"
cmp -s deploy/aws/guide-package.yml "$work/receiver/.github/workflows/package.yml" || {
  echo "::error::保存側のワークフローと配備版が一致しません。"
  exit 1
}
cd "$work/receiver"
test ! -L request.json
jq -ce --arg mode "$mode" --arg sha "$GITHUB_SHA" --argjson id "$GITHUB_RUN_ID" --argjson attempt "$GITHUB_RUN_ATTEMPT" '
  select(.mode == $mode and .commit == $sha and .execution[0] == $id and
         .execution[1] >= 1 and .execution[1] <= $attempt)
  | .dispatch_attempt = $attempt
' <<< "$REQUEST" > request.json
git add -- request.json
git -c user.name=github-actions\[bot\] -c user.email=41898282+github-actions\[bot\]@users.noreply.github.com \
  commit -qm "guide: $mode $GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
commit=$(git rev-parse HEAD)
git push -q origin HEAD:refs/heads/main

# 同じ実行の古い再試行や、別の依頼の完了を今回の成功に数えない。
for _ in {1..120}; do
  receipt=$(git ls-remote --refs origin "refs/tags/success-$commit" "refs/tags/failure-$commit")
  if [[ "$receipt" == "$commit"$'\t'"refs/tags/success-$commit" ]]; then
    if [[ "$mode" == archive ]]; then
      tag=$(jq -r '"sha-" + .commit + "-" + (.execution | map(tostring) | join("-"))' request.json)
      echo "GitHub Packages の非公開設定・匿名取得の拒否と全ファイルの一致を確認しました。版 $tag" >> "$GITHUB_STEP_SUMMARY"
    else
      echo "GitHub Packages の45日経過した操作動画版を確認し、対象を整理しました。" >> "$GITHUB_STEP_SUMMARY"
    fi
    exit 0
  fi
  if [[ -n "$receipt" ]]; then
    echo "::error::非公開の保存処理で失敗または結果の不一致を検出しました。"
    exit 1
  fi
  sleep 10
done
echo "::error::非公開の保存処理の完了を確認できませんでした。"
exit 1
