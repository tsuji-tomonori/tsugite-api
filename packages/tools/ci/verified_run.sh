#!/usr/bin/env bash
# 同じリポジトリ・ブランチ・先端コミットの最新の検証を照合する。
set -euo pipefail
workflow=$1
for ((attempt=0; attempt<240; attempt++)); do
  result=$(gh api --method GET "repos/$GITHUB_REPOSITORY/actions/workflows/$workflow/runs" \
    -f event=pull_request -f head_sha="$PR_HEAD" -f per_page=100 |
    jq -r --arg branch "$PR_BRANCH" --arg repo "$PR_REPO" --argjson pr "$PR_NUMBER" '
      [.workflow_runs[] | select(.head_branch == $branch and .head_repository.full_name == $repo)
       | select((.pull_requests | length) == 0 or any(.pull_requests[]; .number == $pr))]
      | max_by(.id) | if . == null then "waiting" else (.conclusion // .status) end')
  case "$result" in
    success) exit 0 ;;
    waiting|queued|in_progress|requested|pending) sleep 20 ;;
    *) echo "::error::$workflow ($PR_HEAD): $result"; exit 1 ;;
  esac
done
echo "::error::$workflow ($PR_HEAD) の成功を確認できませんでした"
exit 1
