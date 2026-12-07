"""指定したPRの検証、統合、配備、証跡保存をGitHubの読み取り記録から照合する。"""

import argparse
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from packages.tools.ci.check_coverage import github_json


def latest_run(repo, workflow, sha, branch, number=None, head_repo=None):
    event = "pull_request" if number else "push"
    pages = github_json(
        f"repos/{repo}/actions/workflows/{workflow}/runs",
        "-f",
        f"event={event}",
        "-f",
        f"head_sha={sha}",
        "-f",
        "per_page=100",
        "--paginate",
        "--slurp",
    )
    candidates = (
        run
        for page in pages
        for run in page["workflow_runs"]
        if run["event"] == event
        and run["head_sha"] == sha
        and run["head_branch"] == branch
        and (run.get("head_repository") or {}).get("full_name") == (head_repo or repo)
        and (
            not number
            or not run["pull_requests"]
            or any(p["number"] == number for p in run["pull_requests"])
        )
    )
    run = max(candidates, key=lambda r: (r["id"], r["run_attempt"]), default=None)
    if run and number and not run["pull_requests"] and run["conclusion"] == "success":
        artifact = "requirements" if workflow == "pr-gate.yml" else "requirement-evidence"
        with TemporaryDirectory() as directory:
            download = subprocess.run(
                [
                    "gh",
                    "run",
                    "download",
                    str(run["id"]),
                    "--repo",
                    repo,
                    "--name",
                    artifact,
                    "--dir",
                    directory,
                ],
                check=False,
            )
            source = Path(directory) / "source-pr"
            if download.returncode or not source.is_file() or source.read_text().strip() != str(number):
                return {**run, "conclusion": "成果物の対応PR未確認"}
    return run


def state(record):
    if not record:
        return "記録待ち"
    if record["status"] == "completed":
        return record["conclusion"] or "結論未確定"
    return record["status"]


def stages(repo, number):
    pull = github_json(f"repos/{repo}/pulls/{number}")
    head, branch = pull["head"]["sha"], pull["head"]["ref"]
    merged = pull["merge_commit_sha"] if pull["merged_at"] else None
    url = pull["html_url"]
    print(f"PR #{number}　先端 {head}　マージ {merged or '未マージ'}")
    for label, workflow in (("Verify", "check.yml"), ("PR acceptance", "pr-gate.yml")):
        run = latest_run(repo, workflow, head, branch, number, pull["head"]["repo"]["full_name"])
        yield label, state(run), run["html_url"] if run else url
    yield "マージ", "success" if merged else pull["state"], url
    if not merged or pull["base"]["ref"] != "main":
        for label in ("配備", "本番E2E", "証跡保存"):
            yield label, "対象外（mainへのマージ前）", url
        return
    run = latest_run(repo, "deploy.yml", merged, "main")
    jobs = {}
    if run:
        pages = github_json(
            f"repos/{repo}/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs",
            "-f",
            "per_page=100",
            "--paginate",
            "--slurp",
        )
        jobs = {j["name"]: j for page in pages for j in page["jobs"]}
    for label, name in (("配備", "deploy"), ("本番E2E", "deployed-e2e")):
        job = jobs.get(name)
        result = state(job)
        if job and name == "deploy" and result == "success":
            step = next(
                (
                    s
                    for s in job["steps"]
                    if s["name"] == "Deploy the CDK stack and run its database migration"
                ),
                None,
            )
            result = state(step)
        yield label, result, (job or run or pull)["html_url"]
    yield "配備ワークフロー", state(run), (run or pull)["html_url"]
    evidence = latest_run(repo, "evidence.yml", merged, "main")
    result, link = state(evidence), (evidence or pull)["html_url"]
    if result == "success":
        trailers = {f"Source-merge: {merged}", f"Source-pr: {number}", f"Source-head: {head}"}
        pages = github_json(
            f"repos/{repo}/commits",
            "-f",
            "sha=evidence",
            "-f",
            f"since={pull['merged_at']}",
            "-f",
            "per_page=100",
            "--paginate",
            "--slurp",
        )
        match = next(
            (
                c
                for page in pages
                for c in page
                if trailers == set(c["commit"]["message"].strip().split("\n\n")[-1].splitlines())
            ),
            None,
        )
        if match:
            link = match["html_url"]
        else:
            result = "対応する証跡コミット待ち"
    yield "証跡保存", result, link


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=int)
    parser.add_argument("--repo", default=os.getenv("GITHUB_REPOSITORY", "tsuji-tomonori/tsugite-api"))
    args = parser.parse_args(argv)
    if args.pr < 1:
        parser.error("PR番号には正の整数を指定してください")
    pending = None
    try:
        for label, status, url in stages(args.repo, args.pr):
            print(f"{label}　{status}　{url}")
            if status != "success" and pending is None:
                pending = f"{label}　{url}"
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"記録の取得に失敗しました　{error}")
        return 2
    print(f"次に確認　{pending}" if pending else "全工程完了")
    return int(pending is not None)


if __name__ == "__main__":
    raise SystemExit(main())
