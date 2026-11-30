"""フック検証用リポジトリの履歴と作業ツリーを実際のGit操作で確かめる。"""

import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "testing/create_git_hook_fixture.sh"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


@pytest.mark.parametrize(
    "shallow",
    [
        pytest.param(False, id="full", marks=pytest.mark.case_detail("完全な履歴から初期化する")),
        pytest.param(True, id="shallow", marks=pytest.mark.case_detail("深さ1の履歴から初期化する")),
    ],
)
def test_independent_history(tmp_path, shallow):
    """元のHEADと同じツリーで独立した履歴を作り、空のリモートに作成・早送りできる。"""
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q")
    git(source, "config", "user.name", "Fixture")
    git(source, "config", "user.email", "fixture@example.invalid")
    git(source, "config", "commit.gpgsign", "false")
    git(source, "config", "core.hooksPath", "/dev/null")
    git(source, "commit", "-qm", "first", "--allow-empty")
    hook = source / ".githooks/pre-push"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nexit 0\n")
    hook.chmod(0o755)
    git(source, "add", ".")
    git(source, "commit", "-qm", "second")
    if shallow:
        clone = tmp_path / "shallow"
        git(tmp_path, "clone", "-q", "--depth=1", source.as_uri(), str(clone))
        source = clone
    assert git(source, "rev-parse", "--is-shallow-repository") == str(shallow).lower()
    (source / ".githooks/pre-push").write_text("uncommitted\n")
    (source / "untracked").touch()

    work = tmp_path / "work"
    subprocess.run(["bash", SCRIPT, source, work], check=True)
    assert git(work, "rev-parse", "--is-shallow-repository") == "false"
    assert git(work, "rev-list", "--count", "HEAD") == "1"
    assert git(work, "rev-parse", "HEAD") != git(source, "rev-parse", "HEAD")
    assert git(work, "rev-parse", "HEAD^{tree}") == git(source, "rev-parse", "HEAD^{tree}")
    assert (work / ".githooks/pre-push").stat().st_mode & 0o111
    assert not (work / "untracked").exists()

    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(work, "push", str(remote), "HEAD:refs/heads/main")
    git(work, "commit", "-qm", "next", "--allow-empty")
    git(work, "push", str(remote), "HEAD:refs/heads/main")
    assert git(remote, "rev-parse", "refs/heads/main") == git(work, "rev-parse", "HEAD")
