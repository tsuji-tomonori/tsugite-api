"""Verify の Chrome 導入が Ubuntu 公式配布先と必須依存を保つことを検査する。"""

from pathlib import Path
from subprocess import PIPE, CalledProcessError, CompletedProcess

import pytest
import yaml

from packages.tools.ci import install_hosted_chromium as launcher

ROOT = Path(__file__).resolve().parents[3]
DIRECT = """Types: deb
URIs: http://us-west-2.ec2.archive.ubuntu.com/ubuntu/
Suites: noble noble-updates noble-backports
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: https://security.ubuntu.com/ubuntu/
Suites: noble-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
"""
MIRROR = "mirror+file:/etc/apt/apt-mirrors.txt"
MIRRORS = """http://azure.archive.ubuntu.com/ubuntu/ priority:1
https://archive.ubuntu.com/ubuntu/ priority:2
https://security.ubuntu.com/ubuntu/ priority:3
"""


def test_hosted_chromium_accepts_original_ubuntu_mirrors():
    """正式イメージの通常の Ubuntu 配布先と優先順付きの公式ミラーを受け入れる。"""
    launcher.validate_sources(DIRECT, None)
    mirror_sources = DIRECT.replace("http://us-west-2.ec2.archive.ubuntu.com/ubuntu/", MIRROR).replace(
        "https://security.ubuntu.com/ubuntu/", MIRROR
    )
    launcher.validate_sources(mirror_sources, MIRRORS)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    (
        pytest.param(
            "https://security.ubuntu.com/ubuntu/",
            "https://packages.microsoft.com/ubuntu/",
            "公式以外",
            id="vendor",
            marks=pytest.mark.case_detail("既定のMicrosoftソースを含めない。"),
        ),
        pytest.param(
            "https://security.ubuntu.com/ubuntu/",
            "https://archive.ubuntu.com.example.test/ubuntu/",
            "公式以外",
            id="lookalike",
            marks=pytest.mark.case_detail("Ubuntuを装ったホスト名は拒否する。"),
        ),
        pytest.param(
            "Suites: noble-security",
            "Suites: noble-proposed",
            "署名・配布区分",
            id="missing-security",
            marks=pytest.mark.case_detail("セキュリティ更新の代わりに別区分を選ばない。"),
        ),
        pytest.param(
            "universe multiverse",
            "multiverse",
            "コンポーネント",
            id="missing-component",
            marks=pytest.mark.case_detail("既存の必須コンポーネントを省かない。"),
        ),
        pytest.param(
            str(launcher.KEY),
            "/tmp/unapproved.gpg",
            "署名・配布区分",
            id="wrong-key",
            marks=pytest.mark.case_detail("指定のUbuntu公式キー以外を認めない。"),
        ),
        pytest.param(
            str(launcher.KEY),
            str(launcher.KEY) + "\nTrusted: yes",
            "未確認の Ubuntu APT 設定",
            id="trusted-override",
            marks=pytest.mark.case_detail("署名を信頼済み扱いにする設定は拒否する。"),
        ),
    ),
)
def test_hosted_chromium_refuses_unsupported_apt_sources(old, new, message):
    """配布区分・署名が異なる源や公式を装った別ドメインは APT へ渡さない。"""
    with pytest.raises(ValueError, match=message):
        launcher.validate_sources(DIRECT.replace(old, new), None)


def test_hosted_chromium_refuses_non_ubuntu_mirror_in_original_list():
    """ミラー一覧の途中に署名元とは無関係なホストがあれば拒否する。"""
    sources = DIRECT.replace("https://security.ubuntu.com/ubuntu/", MIRROR)
    with pytest.raises(ValueError, match="ミラー"):
        launcher.validate_sources(sources, MIRRORS + "https://example.test/ubuntu/ priority:1\n")


@pytest.mark.parametrize(
    ("failure", "exit_status", "pending"),
    [
        pytest.param(
            "",
            0,
            False,
            id="success",
            marks=pytest.mark.case_detail("成功時に公式依存と同じブラウザーをすべて確認する。"),
        ),
        pytest.param(
            "update",
            100,
            False,
            id="update-failure",
            marks=pytest.mark.case_detail("署名付き索引の取得失敗を成功扱いしない。"),
        ),
        pytest.param(
            "packages",
            100,
            False,
            id="package-failure",
            marks=pytest.mark.case_detail("Ubuntu公式パッケージを取得できなければ停止する。"),
        ),
        pytest.param(
            "download",
            42,
            False,
            id="download-failure",
            marks=pytest.mark.case_detail("ブラウザー取得失敗は既定ブラウザーで代用しない。"),
        ),
        pytest.param(
            "deps",
            1,
            False,
            id="check-failure",
            marks=pytest.mark.case_detail("依存再検査のコマンド失敗を成功扱いしない。"),
        ),
        pytest.param(
            "",
            0,
            True,
            id="pending-package",
            marks=pytest.mark.case_detail("終了コード0でもInstが示す未導入依存を拒否する。"),
        ),
    ],
)
def test_hosted_chromium_propagates_every_install_failure(monkeypatch, failure, exit_status, pending):
    """導入と非特権の依存再検査が同じ専用索引を使い、各段階の失敗をそのまま返す。"""
    monkeypatch.delenv("APT_CONFIG", raising=False)
    calls = {}

    def run(args, *, check, stdout=None, text=False, env=None):
        if args[0] == "/usr/bin/sudo":
            stage = "update" if args[-1] == "update" else "packages"
        elif args[0] == "/usr/bin/apt-get":
            stage = "deps"
        else:
            stage = "download"
        assert check
        assert stage not in calls
        if stage == "deps":
            assert stdout == PIPE and text and env["LC_ALL"] == "C"
            assert "APT_CONFIG" not in env
        else:
            assert stdout is None and not text and env is None
        calls[stage] = args
        if failure == stage:
            raise CalledProcessError(exit_status, args)
        output = "Simulated transaction.\nInst package [old] (new ubuntu)\n" if pending else ""
        return CompletedProcess(args, 0, stdout=output)

    monkeypatch.setattr(launcher.subprocess, "run", run)
    if exit_status:
        with pytest.raises(CalledProcessError) as caught:
            launcher.install(("playwright",))
        assert caught.value.returncode == exit_status
    elif pending:
        with pytest.raises(ValueError, match="APT 依存が残っています"):
            launcher.install(("playwright",))
    else:
        launcher.install(("playwright",))

    stages = ["update", "packages", "download", "deps"]
    attempted = stages if not failure else stages[: stages.index(failure) + 1]
    assert list(calls) == attempted
    update = calls["update"]
    assert update[:3] == ("/usr/bin/sudo", "--", "/usr/bin/apt-get")
    assert update[-3:] == ("-o", "APT::Update::Error-Mode=any", "update")
    assert {update[i + 1] for i, val in enumerate(update) if val == "-o"} >= {
        "Dir::Etc::SourceList=/etc/apt/sources.list.d/ubuntu.sources",
        "Dir::Etc::SourceParts=-",
        "Dir::State::Lists=/var/lib/apt/tsugite-chromium-lists",
        "APT::Get::AllowUnauthenticated=false",
        "Acquire::AllowInsecureRepositories=false",
        "Acquire::AllowDowngradeToInsecureRepositories=false",
        "Acquire::Check-Valid-Until=true",
        "Acquire::Check-Date=true",
    }
    if "packages" in attempted:
        assert calls["packages"] == (
            *update[:-3],
            "install",
            "-y",
            "--no-install-recommends",
            *launcher.PACKAGES,
        )
        assert len(set(launcher.PACKAGES)) == len(launcher.PACKAGES) == 33
        assert {"fonts-ipafont-gothic", "libxfixes3", "libnss3", "xvfb"} <= set(launcher.PACKAGES)
    if "download" in attempted:
        assert calls["download"] == ("playwright", "install", "chromium", "--only-shell")
    if "deps" in attempted:
        assert calls["deps"] == (
            *update[2:-3],
            "install",
            "-s",
            "--no-install-recommends",
            *launcher.PACKAGES,
        )


def test_hosted_chromium_refuses_environment_apt_config(monkeypatch):
    """環境変数による別の APT 設定を特権・非特権どちらの導入処理にも通さない。"""
    monkeypatch.setenv("APT_CONFIG", "/unused/non-hosted-apt.conf")

    def run(*_args, **_kwargs):
        pytest.fail("APT_CONFIG を拒否する前に外部コマンドを起動した")

    monkeypatch.setattr(launcher.subprocess, "run", run)
    with pytest.raises(ValueError, match="APT_CONFIG"):
        launcher.install(("playwright",))


def test_hosted_chromium_scopes_only_verify_browser_shards():
    """Ubuntu の準備を変更しても、2分割とテスト・証跡の手順はそのまま実行する。"""
    check = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8"))
    jobs = check["jobs"]
    browser = jobs["browser"]
    assert browser["runs-on"] == "ubuntu-24.04"
    assert browser["strategy"]["matrix"]["shard"] == [0, 1]
    commands = [step["run"] for step in browser["steps"] if "run" in step]
    assert (
        commands[0]
        == "uv run --locked --all-packages python -m packages.tools.ci.install_hosted_chromium"
    )
    assert (
        'uv run --locked --all-packages python -m packages.tools.ci.ci_browser_shards --count 2 --index "$SHARD"'
        in commands
    )
    assert not any(step.get("continue-on-error") for step in browser["steps"])
    assert any(
        "retry_microsoft_apt.sh" in step.get("run", "") for step in jobs["table-contracts"]["steps"]
    )


def test_hosted_chromium_never_installs_on_a_non_ci_machine(monkeypatch):
    """GitHub Actions 以外ではシステムの変更に進まない。"""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(SystemExit, match="公式 Ubuntu"):
        launcher.main()


@pytest.mark.parametrize(
    ("runner", "job"),
    [
        pytest.param(
            "self-hosted",
            "browser",
            id="self-hosted",
            marks=pytest.mark.case_detail("同じActionsでも自己管理runnerは使わない。"),
        ),
        pytest.param(
            "",
            "browser",
            id="unknown",
            marks=pytest.mark.case_detail("runnerの提供元が分からなければ停止する。"),
        ),
        pytest.param(
            "github-hosted",
            "table-contracts",
            id="unrelated-job",
            marks=pytest.mark.case_detail("別ジョブに候補の特権処理を広げない。"),
        ),
    ],
)
def test_hosted_chromium_limits_install_to_official_verify_browser(monkeypatch, runner, job):
    """公式のブラウザー分割以外では Ubuntu のソースを読む前に拒否する。"""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RUNNER_ENVIRONMENT", runner)
    monkeypatch.setenv("GITHUB_JOB", job)
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    monkeypatch.setattr(launcher.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(
        launcher.platform, "freedesktop_os_release", lambda: {"ID": "ubuntu", "VERSION_ID": "24.04"}
    )
    monkeypatch.setattr(launcher, "version", lambda _package: launcher.PLAYWRIGHT)

    def apt_read_started(_path, *, directory=False):
        pytest.fail("対象外の環境がUbuntuのソース検査まで到達した")

    monkeypatch.setattr(launcher, "trusted_path", apt_read_started)
    with pytest.raises(SystemExit, match="公式 Ubuntu"):
        launcher.main()
