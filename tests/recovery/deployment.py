"""比較元の履歴で実際に配備と公開タグ・配備後E2Eの記録がそろう直近の実行を特定する。"""

import json
import os
import re
import subprocess


def previous_release(runs, repository, jobs, ancestor):
    """完了した配備が失敗していれば、それ以前の成功で代替しない。"""
    for run in sorted(runs, key=lambda row: row["id"], reverse=True):
        sha = run["head_sha"]
        if (
            run["head_repository"]["full_name"] != repository
            or run["event"] != "push"
            or run["head_branch"] != "main"
            or run["path"] != ".github/workflows/deploy.yml"
            or not re.fullmatch(r"[a-f0-9]{40}", sha)
            or not ancestor(sha)
        ):
            continue
        observed = {step["name"]: step["conclusion"] for step in jobs(run["id"])}
        if observed.get("deploy") == "skipped" or (
            observed.get("deploy") == "success"
            and observed.get("deployed-e2e") == "skipped"
            and observed.get("release-tags") == "skipped"
        ):
            continue
        if run["conclusion"] != "success" or any(
            observed.get(name) != "success" for name in ("deploy", "release-tags", "deployed-e2e")
        ):
            raise ValueError(f"{sha}: 直近の配備と配備後試験の成功を確認できません")
        return {"merge": sha, "run": run["id"]}
    raise ValueError("配備済みの比較元が見つかりません")


def deployment():
    repository = os.environ["GITHUB_REPOSITORY"]
    base = os.environ["RECOVERY_BASE_SHA"]

    def fetch(path):
        return json.loads(
            subprocess.check_output(["gh", "api", f"repos/{repository}/actions/{path}"], text=True)
        )

    def ancestor(sha):
        return subprocess.run(["git", "merge-base", "--is-ancestor", sha, base]).returncode == 0

    runs = fetch("workflows/deploy.yml/runs?event=push&branch=main&per_page=30")["workflow_runs"]
    return previous_release(
        runs, repository, lambda number: fetch(f"runs/{number}/jobs?per_page=100")["jobs"], ancestor
    )


if __name__ == "__main__":
    print("release=" + json.dumps(deployment(), separators=(",", ":")))
