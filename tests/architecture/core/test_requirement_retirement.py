"""PRの基点にあった要件・受入条件の消失を、同じPRの明示的な廃止申告と照合する。"""

import subprocess
from pathlib import Path

import pytest

from packages.tools.design.requirements import ITEMS, check_maintenance, read_requirement


def write_item(path, identifier="REQ-901", conditions=("AC-01", "AC-02"), amended=False):
    """現行の要件正本が生成する構造で、合成の要求と検証先を記録する。"""
    clauses = [
        f"<!-- {key} -->\n商品の表示を{'更新' if amended else '確認'}する。\n\n"
        f"> 実装検証 test_display — 表示のみ：{key}の商品情報を確認する。\n"
        for key in conditions
    ]
    template = (
        "# **利用者**は、**商品**を確認できる\n"
        f"<!-- {identifier} -->\n\n"
        "## 背景\n\n商品を一覧に並べる。\n\n"
        "## なぜ必要か\n\n商品を比較するため。\n\n"
        "## 決めた方針\n\n"
        + "\n".join(clauses)
        + "\n### 受入テスト\n\n- 受入テスト `tests/test_sample.py::test_display`\n\n"
        "## 却下した方針\n\n表示がない方法は採用しない。\n\n"
        "### 変更履歴\n\n- 2026-12-01 最初の方針を決めた。\n"
    )
    if amended:
        template += "- 2026-12-16 表示の変更に合わせて条件を整理する。\n"
    path.write_text(template, encoding="utf-8")


@pytest.fixture
def retirement_repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", *args], text=True
        ).strip()

    def commit(message):
        git("add", ".")
        git("commit", "-qm", message)
        return git("rev-parse", "HEAD")

    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    ITEMS.mkdir(parents=True)
    item = ITEMS / "商品表示.md"
    write_item(item)
    return commit("docs: initial"), item, commit


def check_pr(base, body=""):
    """必須PR acceptanceと同じ関数へ、合成コミット上の要件を渡す。"""
    check_maintenance(
        "fix/catalog", base, [read_requirement(p) for p in sorted(ITEMS.rglob("*.md"))], "", body
    )


@pytest.mark.parametrize(
    ("operation", "missing"),
    (
        pytest.param(
            "remove-item",
            "REQ-901",
            id="whole-item",
            marks=pytest.mark.case_detail("要件ファイルを消しても無申告では通さない。"),
        ),
        pytest.param(
            "remove-condition",
            "REQ-901/AC-02",
            id="implementation-only",
            marks=pytest.mark.case_detail("Quintを使わない条件もIDを保全する。"),
        ),
        pytest.param(
            "replace-condition",
            "REQ-901/AC-02",
            id="same-count",
            marks=pytest.mark.case_detail("新IDを足して件数を維持しても旧ID消失を拒否する。"),
        ),
        pytest.param(
            "replace-item",
            "REQ-901",
            id="same-count-items",
            marks=pytest.mark.case_detail("要件数が同じでも別REQへの置き換えを検出する。"),
        ),
    ),
)
def test_stable_requirement_ids_reject_unreported_retirement(retirement_repo, operation, missing):
    """同一件数でも、残るべき固定IDを黙って消した差分は拒否する。"""
    base, item, commit = retirement_repo
    if operation == "remove-item":
        item.unlink()
    elif operation == "replace-item":
        item.unlink()
        write_item(ITEMS / "別の要件.md", "REQ-902", amended=True)
    else:
        conditions = ("AC-01", "AC-03") if operation == "replace-condition" else ("AC-01",)
        write_item(item, conditions=conditions, amended=True)
    commit("docs: update")
    with pytest.raises(ValueError, match=missing):
        check_pr(base)


@pytest.mark.parametrize(
    "whole",
    (
        pytest.param(
            True,
            id="whole-item",
            marks=pytest.mark.case_detail("理由付きの要件廃止は対象機能の削除と一緒に申告できる。"),
        ),
        pytest.param(
            False,
            id="single-condition",
            marks=pytest.mark.case_detail("要件は保ち、廃止した特定条件に理由を付けられる。"),
        ),
    ),
)
def test_requirement_retirement_requires_exact_explicit_scope(retirement_repo, whole):
    """実際に消えた要件または条件だけを、既存の廃止区分と理由付きで申告する。"""
    base, item, commit = retirement_repo
    if whole:
        item.unlink()
        code = Path("packages/demo/src/sample.py")
        code.parent.mkdir(parents=True)
        code.write_text("ENABLED = False\n", encoding="utf-8")
    else:
        write_item(item, conditions=("AC-01",), amended=True)
    commit("docs: retire")
    target = "REQ-901" if whole else "REQ-901/AC-02"
    declaration = f"要件廃止：{target} 対象機能を提供しなくなったため。"
    impact = "要件への影響：機能廃止\n"
    check_pr(base, impact + declaration)
    for not_approval in (
        impact,
        declaration,
        impact + "\n```text\n" + declaration + "\n```",
        impact + "\n<!--\n" + declaration + "\n-->",
        impact + "\n> " + declaration,
    ):
        with pytest.raises(ValueError, match="廃止"):
            check_pr(base, not_approval)
    with pytest.raises(ValueError, match="理由"):
        check_pr(base, impact + f"要件廃止：{target}")
    with pytest.raises(ValueError, match="重複"):
        check_pr(base, impact + declaration + "\n" + declaration)
    with pytest.raises(ValueError, match="対象外"):
        check_pr(base, impact + declaration + "\n要件廃止：REQ-999 誤った対象。")


def test_requirement_retirement_does_not_reopen_prior_decisions(retirement_repo):
    """比較元ですでに廃止された要件を再申告せず、既存IDの文言改訂を許可する。"""
    _, item, commit = retirement_repo
    retired = ITEMS / "廃止済み.md"
    write_item(retired, "REQ-116", ("AC-01",))
    commit("docs: old scope")
    retired.unlink()
    base = commit("fix: previous retirement")
    write_item(item, amended=True)
    commit("docs: rewrite only")
    check_pr(base)


def test_requirements_do_not_treat_a_parallel_addition_as_retired(retirement_repo):
    """分岐後に統合先だけで追加された要件は、このPRの廃止には数えない。"""
    ancestor, item, commit = retirement_repo
    subprocess.run(["git", "switch", "-qc", "scoped-main"], check=True)
    write_item(ITEMS / "先に統合した要件.md", "REQ-902")
    base = commit("docs: different branch")
    subprocess.run(["git", "switch", "-q", "--detach", ancestor], check=True)
    write_item(item, amended=True)
    commit("docs: update retained requirement")
    check_pr(base)
