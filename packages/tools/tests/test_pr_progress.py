"""PRの先端と統合先に一致する実行だけで作業再開地点を決めることを検証する。"""

import subprocess

from packages.tools.ci import pr_progress


def test_progress_tracks_actual_deployment(monkeypatch, capsys):
    """未マージから証跡公開まで、同じ版で実際に実行された最初の未完了工程を表示する。"""
    pull = {
        "head": {"sha": "head", "ref": "topic", "repo": {"full_name": "owner/name"}},
        "base": {"ref": "main"},
        "state": "open",
        "html_url": "pr",
        "merged_at": None,
        "merge_commit_sha": "merge",
    }
    deployment = {
        "name": "deploy",
        "status": "completed",
        "conclusion": "success",
        "steps": [
            {
                "name": "Deploy the CDK stack and run its database migration",
                "status": "completed",
                "conclusion": "success",
            }
        ],
        "html_url": "deployment",
    }
    e2e = {**deployment, "name": "deployed-e2e", "html_url": "e2e"}
    commits = []
    checked = []

    def github(endpoint, *args):
        if endpoint.endswith("/pulls/9"):
            return pull
        if endpoint.endswith("/jobs"):
            assert endpoint.endswith("/runs/5/attempts/2/jobs")
            return [{"jobs": [deployment, e2e]}]
        if endpoint.endswith("/commits"):
            return [commits]
        assert endpoint.endswith("/runs")
        is_pr = "event=pull_request" in args
        sha = "head" if is_pr else "merge"
        assert f"head_sha={sha}" in args
        checked.append(endpoint)
        run = {
            "event": "pull_request" if is_pr else "push",
            "id": 5,
            "run_attempt": 2,
            "head_sha": sha,
            "head_branch": "topic" if is_pr else "main",
            "status": "completed",
            "conclusion": "success",
            "head_repository": {"full_name": "owner/name"},
            "pull_requests": [{"number": 9}],
            "html_url": "matched",
        }
        return [
            {
                "workflow_runs": [
                    run,
                    {**run, "id": 6, "head_sha": "stale", "status": "queued"},
                    {**run, "id": 7, "head_branch": "other", "status": "queued"},
                    {**run, "id": 8, "head_repository": {"full_name": "other/fork"}, "status": "queued"},
                    *(
                        [{**run, "id": 9, "pull_requests": [{"number": 8}], "status": "queued"}]
                        if is_pr
                        else []
                    ),
                ]
            }
        ]

    monkeypatch.setattr(pr_progress, "github_json", github)
    args = ["9", "--repo", "owner/name"]
    assert pr_progress.main(args) == 1
    assert "次に確認　マージ" in capsys.readouterr().out
    assert all("deploy.yml" not in path for path in checked)
    pull["merged_at"] = "2026-12-07T00:01:00Z"
    deployment["status"] = "in_progress"
    assert pr_progress.main(args) == 1
    assert "次に確認　配備" in capsys.readouterr().out
    deployment["status"] = "completed"
    deployment["steps"][0]["conclusion"] = "skipped"
    assert pr_progress.main(args) == 1
    assert "配備　skipped" in capsys.readouterr().out
    deployment["steps"][0]["conclusion"] = "success"
    e2e["conclusion"] = "failure"
    assert pr_progress.main(args) == 1
    assert "次に確認　本番E2E" in capsys.readouterr().out
    e2e["conclusion"] = "success"
    commits.append(
        {
            "commit": {"message": "Source-merge: stale\nSource-pr: 9\nSource-head: head"},
            "html_url": "old",
        }
    )
    assert pr_progress.main(args) == 1
    assert "次に確認　証跡保存" in capsys.readouterr().out
    commits.append(
        {
            "commit": {"message": "証跡\n\nSource-merge: merge\nSource-pr: 9\nSource-head: head"},
            "html_url": "evidence",
        }
    )
    assert pr_progress.main(args) == 0
    assert "証跡保存　success　evidence\n全工程完了" in capsys.readouterr().out


def test_unknown_progress_is_incomplete(monkeypatch, capsys):
    """取得エラーや実行記録がない場合に完了を表示しない。"""

    def unavailable(*args):
        raise subprocess.CalledProcessError(1, "gh api")

    monkeypatch.setattr(pr_progress, "github_json", unavailable)
    assert pr_progress.main(["2"]) == 2
    assert "全工程完了" not in capsys.readouterr().out
    monkeypatch.setattr(pr_progress, "github_json", lambda *args: [{"workflow_runs": []}])
    assert pr_progress.state(pr_progress.latest_run("r", "check.yml", "old", "branch", 2)) == "記録待ち"
