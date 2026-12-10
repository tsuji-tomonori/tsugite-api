#!/usr/bin/env bash
# main に取り込まれた各 PR の Verify 成果物を evidence ブランチに保存する。
set -euo pipefail

target=${GITHUB_SHA:?}

archive=$(mktemp -d)
if git show-ref --verify --quiet refs/remotes/origin/evidence; then
  git worktree add --detach "$archive" refs/remotes/origin/evidence
  previous=$(git -C "$archive" log -1 --format='%(trailers:key=Source-merge,valueonly)')
  git rev-parse --verify "${previous}^{commit}" >/dev/null
  if git merge-base --is-ancestor "$target" "$previous"; then
    echo "この版までの保存処理は完了しています。"
    exit 0
  fi
  git merge-base --is-ancestor "$previous" "$target"
else
  git worktree add --detach "$archive" "$target"
  git -C "$archive" switch --orphan evidence
  first=$(git log --first-parent --diff-filter=A --format=%H "$target" -- .github/workflows/evidence.yml)
  previous=$(git rev-parse "${first}^1")
fi

# PR の統合 SHA で照合し、rebase の途中や PR を経由しないコミットを除く。
pulls=$(mktemp)
gh api --paginate --slurp "repos/$GITHUB_REPOSITORY/pulls?state=closed&base=main&per_page=100" > "$pulls"
match_pull() {
  local parent
  parent=$(git rev-parse --verify --quiet "$1^2") || parent=
  jq -er --arg merge "$1" --arg parent "$parent" --arg repo "$GITHUB_REPOSITORY" '
    [.[][] | select(.merged_at != null and .merge_commit_sha == $merge and
                    .base.ref == "main" and .base.repo.full_name == $repo)]
    | if length > 1 and $parent != "" then map(select(.head.sha == $parent))
        | if length != 1 then error("統合元の PR を特定できません") else . end
      else . end
    | if length == 0 then "skip"
      elif length == 1 and (.[0].head.sha | test("^[a-f0-9]{40}$")) then
        .[0] | [.number, .head.sha] | @tsv
      else error("統合コミットに対応する PR を特定できません") end
  '
}

commits=$(git rev-list --reverse --first-parent "$previous..$target")
for merge in $commits; do
  match=$(match_pull "$merge" < "$pulls")
  if [[ "$match" == skip && "$merge" == "$target" ]]; then
    # push直後は統合結果がPR一覧に反映されるまで時間がかかる。
    for delay in 1 2 4 8; do
      sleep "$delay"
      match=$(gh api --paginate --slurp "repos/$GITHUB_REPOSITORY/commits/$merge/pulls" | match_pull "$merge")
      [[ "$match" == skip ]] || break
    done
  fi
  if [[ "$match" == skip ]]; then
    continue
  fi
  read -r pr head <<< "$match"
  # 同じ head を使う別の PR の Verify を採用しない。
  runs=$(gh api --paginate "repos/$GITHUB_REPOSITORY/actions/workflows/check.yml/runs?event=pull_request&head_sha=$head&per_page=100" |
    jq -r --argjson pr "$pr" '.workflow_runs[] | select(.status == "completed" and .conclusion == "success") |
      if any(.pull_requests[]?; .number == $pr) then [.id, "matched"]
      elif (.pull_requests | length) == 0 then [.id, "unknown"]
      else empty end | @tsv')
  snapshot=
  while read -r run association; do
    [[ -n "$run" ]] || continue
    candidate=$(mktemp -d)
    gh run download "$run" --repo "$GITHUB_REPOSITORY" --name requirement-evidence --dir "$candidate"
    if [[ -f "$candidate/source-pr" ]]; then
      if [[ "$(cat "$candidate/source-pr")" != "$pr" ]]; then
        [[ "$association" != matched ]] || exit 1
        continue
      fi
    elif [[ "$association" != matched ]]; then
      continue
    fi
    snapshot=$candidate
    break
  done <<< "$runs"
  if [[ -z "$snapshot" ]]; then
    echo "::error::PR #$pr の Verify 成功記録が見つかりません ($head)"
    exit 1
  fi
  grep -Fxq "対象コミット　\`$head\`" "$snapshot/report.md"
  test -s "$snapshot/requirements.xml"
  test -d "$snapshot/items"
  if git cat-file -e "$merge:packages/tools/design/development_rules.py" 2>/dev/null; then
    grep -Fxq "検証コミット　\`$head\`" "$snapshot/dev-rule/results.md"
    test -s "$snapshot/dev-rule/results.xml"
  fi
  # Git にはテスト結果を保存する。監査・アクセスログの原文は Verify 成果物で参照する。
  python3 - "$snapshot/items" <<'PYTHON'
from pathlib import Path
import sys
from xml.etree import ElementTree

for path in Path(sys.argv[1]).glob("*.xml"):
    xml = ElementTree.parse(path)
    changed = False
    for properties in xml.iter("properties"):
        for prop in properties.findall("property"):
            if prop.get("name") in {"trace_sample", "access_sample"}:
                properties.remove(prop)
                changed = True
    if changed:
        xml.write(path, encoding="utf-8", xml_declaration=True)
PYTHON

  # 過去のVerify成果物も、作業ツリーに入れる前に現在の公開規則でマスクする。
  python3 -m packages.tools.testing.evidence_mask "$snapshot"

  # 対象外となった要件の旧画像などが今回の証跡に混ざらないよう、毎回入れ替える。
  if [[ -d "$snapshot/infra" ]]; then
    test -s "$snapshot/infra/README.md"
    pages=("$snapshot"/infra/component-*.md)
    for page in "${pages[@]}"; do test -s "$page"; done
    rm -rf -- "$archive/infra"
    mv "$snapshot/infra" "$archive/infra"
    git -C "$archive" add -A -- infra
  fi
  rm -rf -- "$archive/evidence"
  mv "$snapshot" "$archive/evidence"
  git -C "$archive" add -A -- evidence
  git -C "$archive" -c user.name='github-actions[bot]' \
    -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
    commit --allow-empty -m "docs: 要件別の検証証跡を保存 (${merge:0:12})" \
    -m "$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$run" \
    -m "$(printf 'Source-merge: %s\nSource-pr: %s\nSource-head: %s' "$merge" "$pr" "$head")"
  git -C "$archive" push origin HEAD:refs/heads/evidence
done
