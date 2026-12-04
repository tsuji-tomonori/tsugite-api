"""過去の障害Issueをもとに配備失敗通知の再送を検証する。"""

import json
import os
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
REPO = "tsuji-tomonori/tsugite-api"
RUNS = f"https://github.com/{REPO}/actions/runs"


def incident(run):
    return {
        "user": {"login": "github-actions[bot]"},
        "body": f"実行記録 {RUNS}/{run} 。反映状況とDB移行の互換性を確認\n\n調査結果",
        "state": "closed",
    }


def notify(tmp_path, issues, run, *, api_exit=0):
    script = yaml.safe_load((ROOT / ".github/workflows/deploy.yml").read_text())
    command = script["jobs"]["notify"]["steps"][-1]["run"]
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/bin/bash\nset -eu\n"
        'if [[ "$1" == api ]]; then\n'
        '  [[ "$*" == *"--paginate"* && "$*" == *"state=all"* ]] || exit 2\n'
        '  [[ "$API_EXIT" == 0 ]] || exit "$API_EXIT"\n'
        '  jq -r "${@: -1}" <<< "$ISSUES"\n'
        'elif [[ "$1 $2" == "issue create" ]]; then\n'
        '  echo "$*" >> created\n'
        "else exit 2; fi\n"
    )
    gh.chmod(0o755)
    result = subprocess.run(
        ["bash", "-eu", "-o", "pipefail", "-c", command],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "ISSUES": json.dumps(issues),
            "API_EXIT": str(api_exit),
            "GITHUB_REPOSITORY": REPO,
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_RUN_ID": str(run),
            "GITHUB_SHA": "a" * 40,
            "RUNNER_TEMP": str(tmp_path),
        },
        check=False,
    )
    created = tmp_path / "created"
    return result.returncode, created.read_text().splitlines() if created.exists() else []


def test_repeat_of_recorded_run(tmp_path):
    """同じ実行を記録した障害が終了していても二つ目のIssueを起票しない。"""
    assert notify(tmp_path, [incident(46250329237)], 46250329237) == (0, [])


def test_separate_board_failure(tmp_path):
    """同じ試験の別実行が失敗した場合は独立した実行へのリンクを一度記録する。"""
    code, created = notify(tmp_path, [incident(46801703273)], 46902859876)
    assert code == 0 and len(created) == 1 and f"{RUNS}/46902859876 " in created[0]


def test_unrelated_reference(tmp_path):
    """番号が前方一致する実行や利用者による参照では新規障害の通知を抑止しない。"""
    existing = incident(123)
    existing["user"] = {"login": "reporter"}
    pull = {**incident(123), "pull_request": {"url": "example"}}
    code, created = notify(tmp_path, [incident(1234), existing, pull], 123)
    assert code == 0 and len(created) == 1


def test_listing_failure(tmp_path):
    """既存記録を取得できなければ通知処理を失敗させて再試行可能にする。"""
    code, created = notify(tmp_path, [], 123, api_exit=1)
    assert code != 0 and not created
