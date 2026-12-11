"""検証実行を再試行しても、確かな証跡だけを選ぶ。"""

import subprocess
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest

from packages.tools.ci import verified_artifact

HEAD = "a" * 40
REPORT = f"対象コミット　`{HEAD}`\n"
EVIDENCE = "requirement-evidence"


@pytest.fixture
def artifacts(monkeypatch):
    """GitHub APIから返る実行内の一覧と、ID別のZIPの読み取りを差し替える。"""
    archive = {}
    entries = []
    downloaded = []

    def add(
        artifact,
        *,
        name=EVIDENCE,
        pr="408",
        report=REPORT,
        verdict="<testsuite/>",
        freshness="2026-12-11T06:46:47Z",
        expired=False,
        available=True,
    ):
        entries.append({"id": artifact, "name": name, "created_at": freshness, "expired": expired})
        if not available:
            return
        with BytesIO() as content:
            with ZipFile(content, "w") as bundle:
                if pr is not None:
                    bundle.writestr("source-pr", pr + "\n")
                if report is not None:
                    bundle.writestr("report.md", report)
                if verdict is not None:
                    bundle.writestr("requirements.xml", verdict)
            archive[artifact] = content.getvalue()

    def github_json(path, *args):
        assert path == "repos/owner/repo/actions/runs/87/artifacts"
        assert "--paginate" in args and "--slurp" in args
        return [{"artifacts": [entry]} for entry in entries]

    def fetch(argv, *, stdout, check):
        (path,) = argv[2:]
        assert path.startswith("repos/owner/repo/actions/artifacts/") and path.endswith("/zip")
        artifact = int(path.split("/")[-2])
        downloaded.append(artifact)
        if artifact not in archive:
            return subprocess.CompletedProcess(argv, 1)
        stdout.write(archive[artifact])
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(verified_artifact, "github_json", github_json)
    monkeypatch.setattr(verified_artifact.subprocess, "run", fetch)
    return add, downloaded


def test_successful_attempt_uses_exact_archived_id(artifacts, tmp_path: Path):
    """古い失敗成果物のIDが大きくても、別ページの正しい新しい成果物だけを展開する。"""
    add, read = artifacts
    add(940, pr=None, verdict='<testsuite failures="98"/>', freshness="2026-12-11T06:36:26Z")
    add(901)
    add(950, expired=True)
    add(951, name="requirements")
    assert verified_artifact.download("owner/repo", 87, EVIDENCE, 408, HEAD, tmp_path) == 901
    assert read == [901], "[verified-artifact-prefers-latest-time]"
    assert (tmp_path / "source-pr").read_text(encoding="utf-8") == "408\n"


def test_wrong_or_missing_newest_copy_does_not_win(artifacts, tmp_path: Path):
    """同名でも取得できない、別PR、別SHAの成果物は選ばず、照合した一つだけを展開する。"""
    add, read = artifacts
    add(903, available=False)
    add(902, pr="407")
    add(901, report=REPORT.replace(HEAD, "b" * 40))
    add(900)
    assert verified_artifact.download("owner/repo", 87, EVIDENCE, 408, HEAD, tmp_path) == 900
    assert read == [903, 902, 901, 900]


@pytest.mark.parametrize(
    "kwargs",
    [
        pytest.param({"pr": None}, id="missing-pr", marks=pytest.mark.case_detail("対応PRの記録がない")),
        pytest.param({"pr": "407"}, id="wrong-pr", marks=pytest.mark.case_detail("PR番号が異なる")),
        pytest.param(
            {"report": None}, id="missing-sha", marks=pytest.mark.case_detail("先端の記録がない")
        ),
        pytest.param(
            {"verdict": '<testsuite failures="1"/>'},
            id="failed",
            marks=pytest.mark.case_detail("失敗した受入条件が残っている"),
        ),
        pytest.param(
            {"verdict": "<testsuite><error/></testsuite>"},
            id="error",
            marks=pytest.mark.case_detail("XMLの明細に未完了エラーがある"),
        ),
    ],
)
def test_incorrect_evidence_fails_closed(artifacts, tmp_path: Path, kwargs):
    """すべての候補が不適合なら、出力も合格判定も作らない。"""
    add, _ = artifacts
    add(903, **kwargs)
    with pytest.raises(ValueError, match=r"PR #408"):
        verified_artifact.download("owner/repo", 87, EVIDENCE, 408, HEAD, tmp_path)
    assert not tuple(tmp_path.iterdir())


def test_legacy_evidence_requires_matching_run_and_one_copy(artifacts):
    """PRの明示がなかった旧記録は、実行とPRの対応が既知で候補が一つの場合だけ扱う。"""
    add, _ = artifacts
    add(903, pr=None)
    assert verified_artifact.download("owner/repo", 87, EVIDENCE, 408, HEAD, matched=True) == 903
    add(902, pr=None)
    with pytest.raises(ValueError, match=r"PR #408"):
        verified_artifact.download("owner/repo", 87, EVIDENCE, 408, HEAD, matched=True)


def test_pr_acceptance_can_confirm_generated_requirement_output(artifacts):
    """PR受け付けの成果物は対応PRを確認し、Verify固有のJUnitや表題には依存しない。"""
    add, _ = artifacts
    add(903, name="requirements", pr="408", report=None, verdict=None)
    assert verified_artifact.download("owner/repo", 87, "requirements", 408, HEAD) == 903


def test_evidence_from_separate_archives_is_not_mixed(artifacts, tmp_path: Path):
    """展開先に別の記録が残っている場合は、APIを呼ばず既存のファイルを保つ。"""
    _, read = artifacts
    old = tmp_path / "report.md"
    old.write_text("既存記録", encoding="utf-8")
    with pytest.raises(ValueError, match="空のディレクトリ"):
        verified_artifact.download("owner/repo", 87, EVIDENCE, 408, HEAD, tmp_path)
    assert read == []
    assert old.read_text(encoding="utf-8") == "既存記録"
