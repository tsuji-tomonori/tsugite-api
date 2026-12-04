#!/usr/bin/env bash
# 同じリポジトリ・ブランチ・先端コミットの最新の検証を照合する。
set -euo pipefail
workflow=$1
event=${2:-pull_request}
if [[ "$event" == push ]]; then
  PR_HEAD=$GITHUB_SHA
  PR_BRANCH=main
  PR_REPO=$GITHUB_REPOSITORY
fi
for ((attempt=0; attempt<240; attempt++)); do
  result=$(gh api --method GET "repos/$GITHUB_REPOSITORY/actions/workflows/$workflow/runs" \
    -f event="$event" -f head_sha="$PR_HEAD" -f per_page=100 |
    jq -r --arg head "$PR_HEAD" --arg event "$event" --arg branch "$PR_BRANCH" --arg repo "$PR_REPO" --argjson pr "$PR_NUMBER" '
      [.workflow_runs[] | select(.head_sha == $head and .head_branch == $branch and .head_repository.full_name == $repo)
       | select($event == "push" or (.pull_requests | length) == 0 or any(.pull_requests[]; .number == $pr))]
      | max_by(.id) | if . == null then "waiting"
        elif .conclusion == "success" and $event == "pull_request" and (.pull_requests | length) == 0 then "artifact:" + (.id | tostring)
        elif .conclusion == "success" then "success:" + (.id | tostring)
        else (.conclusion // .status) end')
  case "$result" in
    success:*) echo "${result#success:}"; exit 0 ;;
    artifact:*)
      artifact=requirement-evidence
      if [[ "$workflow" == pr-gate.yml ]]; then artifact=requirements; fi
      folder=$(mktemp -d)
      gh run download "${result#artifact:}" --repo "$GITHUB_REPOSITORY" --name "$artifact" --dir "$folder"
      test "$(cat "$folder/source-pr")" = "$PR_NUMBER"
      echo "${result#artifact:}"
      exit 0 ;;
    waiting|queued|in_progress|requested|pending) sleep 20 ;;
    *) echo "::error::$workflow ($PR_HEAD): $result"; exit 1 ;;
  esac
done
echo "::error::$workflow ($PR_HEAD) の成功を確認できませんでした"
exit 1
