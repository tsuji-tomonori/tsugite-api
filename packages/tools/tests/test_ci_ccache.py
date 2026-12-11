"""CIのコンパイラーキャッシュ準備がAPTの一時障害だけを再試行することを確かめる。"""

import os
from pathlib import Path
from shutil import which
from subprocess import run

import pytest

ROOT = Path(__file__).resolve().parents[3]
APT_403 = (
    "E: Failed to fetch https://packages.microsoft.com/ubuntu/24.04/prod/dists/noble/InRelease"
    "  403  Forbidden"
)
UPDATE = "apt-get update -qq"
INSTALL = "apt-get install -y --no-install-recommends ccache"
ZERO_STATS = "ccache --zero-stats"


@pytest.mark.parametrize(
    ("installed", "github", "message", "failures", "expected_calls", "expected_exit"),
    (
        pytest.param(
            True,
            True,
            APT_403,
            2,
            [ZERO_STATS],
            0,
            id="installed",
            marks=pytest.mark.case_detail("ccacheがすでにあればAPTを呼ばず統計だけを初期化する。"),
        ),
        pytest.param(
            False,
            True,
            "",
            0,
            [UPDATE, INSTALL, ZERO_STATS],
            0,
            id="first-pass",
            marks=pytest.mark.case_detail("初回成功時は索引更新と導入が各1回だけ実行される。"),
        ),
        pytest.param(
            False,
            True,
            APT_403,
            1,
            [UPDATE, UPDATE, INSTALL, ZERO_STATS],
            0,
            id="recover",
            marks=pytest.mark.case_detail(
                "Microsoftの索引403は更新だけ再試行し、導入は1回だけ実行する。"
            ),
        ),
        pytest.param(
            False,
            True,
            APT_403,
            2,
            [UPDATE, UPDATE],
            100,
            id="persistent",
            marks=pytest.mark.case_detail("再試行でも403なら導入・統計初期化・環境登録へ進まない。"),
        ),
        pytest.param(
            False,
            True,
            "E: Temporary failure resolving ubuntu.invalid",
            1,
            [UPDATE],
            100,
            id="unrelated",
            marks=pytest.mark.case_detail("無関係の索引エラーは再試行せず失敗を返す。"),
        ),
        pytest.param(
            False,
            False,
            APT_403,
            1,
            [UPDATE],
            100,
            id="local",
            marks=pytest.mark.case_detail("GitHub Actions以外では同じ索引403でも再試行しない。"),
        ),
    ),
)
def test_ccache_preparation_uses_shared_apt_retry(
    tmp_path, installed, github, message, failures, expected_calls, expected_exit
):
    """ccacheの導入を実行する回数と、準備に失敗した場合の終了状態を検証する。"""
    commands = tmp_path / "bin"
    commands.mkdir()
    for name in ("bash", "dirname", "grep", "ln", "mktemp", "rm", "tee"):
        executable = which(name)
        assert executable is not None
        (commands / name).symlink_to(executable)

    ccache = tmp_path / "fake-ccache"
    ccache.write_text(
        """#!/usr/bin/env bash
set -euo pipefail
test "$CCACHE_DIR" = "$RUNNER_TEMP/tsugite-ccache"
printf 'ccache %s\n' "$*" >> "$CALLS"
"""
    )
    ccache.chmod(0o755)
    if installed:
        (commands / "ccache").symlink_to(ccache)

    sudo = commands / "sudo"
    sudo.write_text(
        """#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$*" >> "$CALLS"
case "$*" in
  'apt-get update -qq')
    attempts=0
    if [[ -f $COUNTER ]]; then read -r attempts < "$COUNTER"; fi
    printf '%s\n' "$((attempts + 1))" > "$COUNTER"
    if (( attempts < FAILURES )); then
      printf '%s\n' "$MESSAGE" >&2
      exit 100
    fi
    ;;
  'apt-get install -y --no-install-recommends ccache')
    ln -s "$FAKE_CCACHE" "$COMMANDS/ccache"
    ;;
  *)
    exit 91
    ;;
esac
"""
    )
    sudo.chmod(0o755)

    calls = tmp_path / "calls"
    github_env = tmp_path / "github-env"
    completed = run(
        [str(commands / "bash"), str(ROOT / "packages/tools/ci/setup_ccache.sh")],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": str(commands),
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_ACTIONS": str(github).lower(),
            "GITHUB_ENV": str(github_env),
            "CALLS": str(calls),
            "COUNTER": str(tmp_path / "counter"),
            "COMMANDS": str(commands),
            "FAILURES": str(failures),
            "FAKE_CCACHE": str(ccache),
            "MESSAGE": message,
        },
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == expected_exit, "[ccache-apt-retry-before-install]"
    assert calls.read_text().splitlines() == expected_calls
    if expected_exit == 0:
        assert github_env.read_text().splitlines() == [
            f"CCACHE_DIR={tmp_path}/tsugite-ccache",
            "CCACHE_COMPILERCHECK=content",
            "CMAKE_C_COMPILER_LAUNCHER=ccache",
            "CMAKE_CXX_COMPILER_LAUNCHER=ccache",
        ]
    else:
        assert not github_env.exists()
    assert not message or not failures or installed or message in completed.stderr + completed.stdout
