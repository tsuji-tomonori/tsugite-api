#!/usr/bin/env bash
set -euo pipefail

# CDK と同じ、既に許可済みの配備ロールに読み取りを限定する。
identity=$(aws sts get-caller-identity --query '[Account,Arn]' --output text)
IFS=$'\t' read -r account source_arn <<< "$identity"
[[ "$account" =~ ^[0-9]{12}$ && "$source_arn" =~ ^arn:([a-z0-9-]+):sts::${account}:assumed-role/ ]]
partition=${BASH_REMATCH[1]}
role="arn:$partition:iam::$account:role/cdk-hnb659fds-deploy-role-$account-${AWS_REGION:?}"
credentials=$(aws sts assume-role --role-arn "$role" \
  --role-session-name "scope-precheck-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:?}" \
  --duration-seconds 900 \
  --query 'Credentials.[AccessKeyId,SecretAccessKey,SessionToken]' --output text)
IFS=$'\t' read -r key secret session <<< "$credentials"
for value in "$key" "$secret" "$session"; do
  [[ -n "$value" && "$value" != None ]]
done

outputs="${RUNNER_TEMP:?}/compatibility-outputs.json"
errors="$RUNNER_TEMP/compatibility-errors.txt"
if ! AWS_ACCESS_KEY_ID="$key" AWS_SECRET_ACCESS_KEY="$secret" AWS_SESSION_TOKEN="$session" \
  aws cloudformation describe-stacks --stack-name TsugiteApi \
    --query 'Stacks[0].Outputs' --output json > "$outputs" 2> "$errors"; then
  # 初回配備だけは空として扱う。権限、通信、別スタック等の失敗は通さない。
  if [[ "$(cat "$errors")" != 'An error occurred (ValidationError) when calling the DescribeStacks operation: Stack with id TsugiteApi does not exist' ]]; then
    cat "$errors" >&2
    exit 1
  fi
  printf '[]\n' > "$outputs"
fi
unset credentials key secret session value

prior_sha=$(".venv/bin/python" \
  -m packages.tools.ci.check_scope_compatibility --stack-outputs "$outputs")
if [[ -n "$prior_sha" ]]; then
  runs=$(gh api "repos/${GITHUB_REPOSITORY:?}/actions/workflows/deploy.yml/runs?head_sha=$prior_sha&branch=main&event=push&status=success&per_page=30" \
    --jq '.workflow_runs[].id')
  verified=false
  for run in $runs; do
    jobs=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$run/jobs?per_page=100" \
      --jq '.jobs[] | select(.name == "deployed-e2e" and .conclusion == "success") | .id')
    if [[ -n "$jobs" ]]; then
      verified=true
      break
    fi
  done
  [[ "$verified" == true ]]
fi
