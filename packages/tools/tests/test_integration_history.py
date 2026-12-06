"""一時リポジトリの第一親、受入条件の変更、削除時の参照先を照合する。"""

import sys
from pathlib import Path

import pytest

from packages.tools.design import integration_history as audit


def repository(folder, monkeypatch):
    monkeypatch.chdir(folder)
    audit.git("init", "-q", "-b", "main")
    audit.git("config", "user.email", "test@example.invalid")
    audit.git("config", "user.name", "Test")
    path = Path("docs/requirements/items/試験.md")
    path.parent.mkdir(parents=True)
    path.write_text(
        "# 要件\n<!-- REQ-001 -->\n## 決めた方針\n<!-- AC-01 -->\nA\n> 実装検証 test_a\n"
        "<!-- AC-02 -->\nB\n> 実装検証 test_b\n### 受入テスト\n",
        encoding="utf-8",
    )
    audit.git("add", ".")
    audit.git("commit", "-qm", "初回")
    return path


def test_first_parent_changes_and_deleted_requirement(tmp_path, monkeypatch):
    """直接変更とマージを一度ずつ数え、変更した条件と削除直前に読めた原本を表示する。"""
    path = repository(tmp_path, monkeypatch)
    audit.git("switch", "-qc", "feature")
    path.write_text(path.read_text(encoding="utf-8").replace("test_b", "test_new"), encoding="utf-8")
    audit.git("commit", "-qam", "試験を変更")
    side = audit.git("rev-parse", "HEAD").strip()
    audit.git("switch", "-q", "main")
    Path("logic.py").write_text("VALUE = 1\n", encoding="utf-8")
    audit.git("add", ".")
    audit.git("commit", "-qm", "直接統合")
    audit.git("merge", "--no-ff", "-qm", "Merge pull request #42 from project/feature", "feature")
    merge = audit.git("rev-parse", "HEAD").strip()
    audit.git("rm", "-q", str(path))
    audit.git("commit", "-qm", "要件を廃止")
    output = Path("artifacts/history.md")
    monkeypatch.setattr(sys, "argv", ["history", "--output", str(output)])
    audit.main()
    report = output.read_text(encoding="utf-8")
    assert "統合差分 4 件（マージ 1 件、初回・直接 3 件）" in report
    assert f"/commit/{side}" not in report
    section = report.split(f"### [{merge[:12]}]", 1)[1].split("### ", 1)[0]
    assert "[PR #42](" in section and "/pull/42)" in section
    assert "REQ-001（AC-02）" in section and "AC-01" not in section
    deleted = report.rsplit("### ", 1)[1]
    assert "| D | 要件原本 |" in deleted and f"/blob/{merge}/" in deleted
    assert "REQ-001（AC-01、AC-02）" in deleted


def test_pre_identifier_and_incomplete_checkout(tmp_path, monkeypatch):
    """識別子導入前の原本を区別し、履歴を途中まで取得した作業ツリーで全件とは判定しない。"""
    path = repository(tmp_path, monkeypatch)
    path.write_text("# 旧形式\n## 決めた方針\n条件\n", encoding="utf-8")
    audit.git("add", ".")
    audit.git("commit", "-qm", "資料を変更")
    older = Path("docs/requirements/items/旧形式.md")
    older.write_text("# 旧形式\n", encoding="utf-8")
    audit.git("add", ".")
    audit.git("commit", "-qm", "識別子導入前の例")
    assert "REQ-ID導入前（AC-ID導入前または個別条件なし）" in audit.render(
        "HEAD", "https://example.invalid"
    )
    Path(audit.git("rev-parse", "--git-path", "shallow").strip()).write_text(
        audit.git("rev-parse", "HEAD^"), encoding="ascii", newline="\n"
    )
    with pytest.raises(ValueError, match="初回コミット"):
        audit.render("HEAD", "https://example.invalid")
