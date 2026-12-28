"""パッケージ保存の依頼と完了の照合をネットワークから隔離したGitで検証する。"""

import json
import os
import subprocess
from hashlib import sha256
from pathlib import Path

import pytest

from tests.support.video.publish import package_request


def test_guide_package_dispatch(tmp_path, monkeypatch):
    """マージ時の保存と定期整理を区別し、該当する依頼で成功した場合だけ完了を表示する。"""
    target = tmp_path / "private.git"
    checkout = tmp_path / "work"
    summary = tmp_path / "summary"
    commit = "a" * 40
    rows = {
        "ScopeCompatibilitySource": commit,
        "GuidePackageRole": "arn:aws:iam::111111111111:role/GuideReader",
        "GuideVideoBucket": "private-guide",
        "PortalUrl": "https://example.cloudfront.net",
    }
    replay = tmp_path / "replay"
    replay.mkdir()
    (replay / "index.json").write_bytes(b"verified")
    os.utime(replay / "index.json", (1767225600, 1767225600))
    monkeypatch.setenv("AWS_REGION", "ap-northeast-1")
    monkeypatch.setenv("GUIDE_SOURCE_EVENT", "pull_request")
    with pytest.raises(ValueError, match="発行順序"):
        package_request(rows, (123, 1), 21, replay)
    monkeypatch.setenv("GUIDE_SOURCE_EVENT", "schedule")
    expire = package_request(rows, (123, 1), 21, replay)
    assert expire == {"commit": commit, "execution": (123, 1), "mode": "expire"}
    monkeypatch.setenv("GUIDE_SOURCE_EVENT", "push")
    archive = package_request(rows, (123, 1), 21, replay)
    assert archive == {
        "commit": commit,
        "execution": (123, 1),
        "mode": "archive",
        "bucket": "private-guide",
        "role": rows["GuidePackageRole"],
        "region": "ap-northeast-1",
        "deployment": 21,
        "index_sha256": sha256(b"verified").hexdigest(),
        "created": "2026-01-01T00:00:00Z",
    }
    env = {
        "HOME": str(tmp_path),
        "PATH": os.environ["PATH"],
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": f"url.{target.as_uri()}.insteadOf",
        "GIT_CONFIG_VALUE_0": "git@github.com:tsuji-tomonori/tsugite-api-videos.git",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": commit,
        "GITHUB_REPOSITORY": "tsuji-tomonori/tsugite-api",
        "GITHUB_EVENT_NAME": "workflow_run",
        "GITHUB_RUN_ID": "123",
        "GITHUB_STEP_SUMMARY": str(summary),
        "GUIDE_PACKAGE_DISPATCH_KEY": "test-only-value",
    }

    def git(cwd, *args):
        return subprocess.check_output(["git", *args], env=env, cwd=cwd, text=True, timeout=15).strip()

    git(tmp_path, "init", "--bare", "-b", "main", str(target))
    git(tmp_path, "init", "-b", "main", str(checkout))
    workflow = checkout / ".github/workflows/package.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_bytes(Path("deploy/aws/guide-package.yml").read_bytes())
    git(checkout, "add", ".github")
    git(checkout, "-c", "user.name=Test", "-c", "user.email=demo@example.org", "commit", "-m", "init")
    git(checkout, "push", str(target), "main")

    def dispatch(attempt, event, request, result="success", ref="HEAD"):
        hook = target / "hooks/post-receive"
        hook.write_text(
            f'#!/bin/sh\nread old new branch\ngit update-ref "refs/tags/{result}-$new" {ref}\n'
        )
        hook.chmod(0o700)
        completed = subprocess.run(
            ["bash", "packages/tools/ci/request_guide_package.sh"],
            env={
                **env,
                "SOURCE": event,
                "GITHUB_RUN_ATTEMPT": str(attempt),
                "REQUEST": json.dumps(request),
            },
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert env["GUIDE_PACKAGE_DISPATCH_KEY"] not in completed.stdout + completed.stderr
        return completed.returncode

    start = git(target, "rev-parse", "HEAD")
    assert dispatch(1, "schedule", archive) != 0
    assert dispatch(1, "push", expire) != 0
    assert dispatch(1, "push", {**archive, "role": ""}) != 0
    assert git(target, "rev-parse", "HEAD") == start
    assert dispatch(1, "push", archive) == 0
    assert f"sha-{commit}-123-1" in summary.read_text()
    assert json.loads(git(target, "show", "HEAD:request.json")) == {
        **archive,
        "execution": [123, 1],
        "dispatch_attempt": 1,
    }
    assert dispatch(2, "schedule", expire) == 0
    assert "45日" in summary.read_text()
    previous = summary.read_bytes()
    assert dispatch(3, "push", archive, result="failure") != 0
    assert dispatch(4, "push", archive, ref="HEAD^") != 0, "[guide-package-receipt]"
    assert summary.read_bytes() == previous
    assert git(target, "diff", "--name-only", start, "HEAD") == "request.json"
