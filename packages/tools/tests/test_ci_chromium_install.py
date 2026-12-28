"""Chromium導入の再試行条件と、CIが共通の準備手順を使うことを確かめる。"""

from pathlib import Path
from subprocess import run

import pytest

ROOT = Path(__file__).resolve().parents[3]
RUNNER = "packages/tools/ci/retry_microsoft_apt.sh"
APT_403 = (
    "E: Failed to fetch https://packages.microsoft.com/ubuntu/24.04/prod/dists/noble/InRelease"
    "  403  Forbidden"
)
OTHER_FAILURE = "E: Unable to locate package libexample"


@pytest.mark.parametrize(
    ("github", "first_status", "message", "second_status", "attempts", "exit_status"),
    (
        pytest.param(
            True,
            0,
            "",
            99,
            1,
            0,
            id="success",
            marks=pytest.mark.case_detail("初回で導入できれば余分な再試行をしない。"),
        ),
        pytest.param(
            True,
            100,
            APT_403,
            0,
            2,
            0,
            id="transient",
            marks=pytest.mark.case_detail("APT配布元のHTTP 403を検出し、同じ引数で再試行する。"),
        ),
        pytest.param(
            True,
            100,
            APT_403,
            73,
            2,
            73,
            id="persistent",
            marks=pytest.mark.case_detail("二度目も失敗した場合は二度目の終了コードを返す。"),
        ),
        pytest.param(
            True,
            100,
            OTHER_FAILURE,
            0,
            1,
            100,
            id="other-error",
            marks=pytest.mark.case_detail("無関係の依存不足は最初のエラーを返す。"),
        ),
        pytest.param(
            False,
            100,
            APT_403,
            0,
            1,
            100,
            id="local",
            marks=pytest.mark.case_detail("GitHub Actions以外では同じエラーでも再試行しない。"),
        ),
        pytest.param(
            True,
            100,
            "E: Failed to fetch https://packages.microsoft.com/repo/pool/libexample.deb  403  Forbidden",
            0,
            1,
            100,
            id="not-repository-index",
            marks=pytest.mark.case_detail("索引ではない配布物のHTTP 403は再試行しない。"),
        ),
        pytest.param(
            True,
            7,
            "403 Forbidden for https://example.test",
            0,
            1,
            7,
            id="other-403",
            marks=pytest.mark.case_detail("他の配布先のHTTP 403ではインストールをやり直さない。"),
        ),
    ),
)
def test_chromium_install_retries_only_hosted_apt_fetch_failure(
    tmp_path, monkeypatch, github, first_status, message, second_status, attempts, exit_status
):
    """GitHubの特定APT障害だけを一度再試行し、永続する失敗は終了コードに残す。"""
    installer = tmp_path / "fake-installer"
    installer.write_text(
        """#!/usr/bin/env bash
set -eu
printf '%s\\n' "$*" >> "$LOG_CALLS"
if [[ $(wc -l < "$LOG_CALLS") == 1 ]]; then
  printf '%s\\n' "$FIRST_MESSAGE" >&2
  exit "$FIRST_STATUS"
fi
echo "second attempt"
exit "$SECOND_STATUS"
"""
    )
    installer.chmod(0o755)
    calls = tmp_path / "calls"
    monkeypatch.setenv("GITHUB_ACTIONS", "true" if github else "false")
    monkeypatch.setenv("LOG_CALLS", str(calls))
    monkeypatch.setenv("FIRST_STATUS", str(first_status))
    monkeypatch.setenv("FIRST_MESSAGE", message)
    monkeypatch.setenv("SECOND_STATUS", str(second_status))
    args = ["install", "--with-deps", "chromium", "--only-shell"]
    completed = run(
        ["bash", str(ROOT / RUNNER), str(installer), *args],
        cwd=tmp_path,
        check=False,
        capture_output=True,
        text=True,
    )
    output = completed.stdout + completed.stderr
    assert completed.returncode == exit_status, "[browser-apt-retry-preserves-failure]"
    assert calls.read_text().splitlines() == [" ".join(args)] * attempts
    assert output.count("準備コマンドを一度だけ再試行します") == attempts - 1
    assert not message or message in output


def test_all_hosted_chromium_system_dependency_installs_use_the_retry_wrapper():
    """PR・main・配備後確認のブラウザー準備が同じシステム依存導入手順を使う。"""
    installer = "playwright install --with-deps chromium --only-shell"
    routes = {ROOT / "Taskfile.yml", *(ROOT / ".github").rglob("*.yml")}
    covered = set()
    for route in routes:
        for line in route.read_text().splitlines():
            if installer in line:
                assert f"bash {RUNNER} " in line, route
                covered.add(route.relative_to(ROOT).as_posix())
    assert covered == {
        "Taskfile.yml",
        ".github/workflows/check.yml",
        ".github/workflows/main-quality.yml",
        ".github/workflows/guide-videos.yml",
        ".github/actions/guide-videos/action.yml",
        ".github/actions/cloudfront-portal-e2e/action.yml",
    }
    mutation = (ROOT / ".github/workflows/mutation.yml").read_text()
    assert "run: task browser:install" in mutation
