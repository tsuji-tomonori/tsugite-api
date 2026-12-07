"""一時リポジトリの分岐点と変更した方針から、同じPRの形式仕様だけを照合する。"""

import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from packages.tools.design import formal_changes as gate

POLICY = "申請を承認する。\n\n> Quint review.approveTest — 承認時の状態を観測する。"
DISPLAY = "バナーを閉じる。\n\n> 実装検証 test_banner — 表示のみ：閉じた後の画面を検査する。"


def item(policy):
    return (
        f"# **利用者**は、操作できる\n\n## 決めた方針\n\n{policy}\n\n### 受入テスト\n\n"
        "- 受入テスト `packages/frontend/tests/test_banner.py::test_banner`\n"
        f"\n### 変更履歴\n\n- 2026-11-29 {policy.splitlines()[0]} {policy.partition(chr(8212))[0].splitlines()[-1]}\n"
    )


@pytest.fixture
def pr(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    gate.git("init", "-q")
    gate.git("config", "user.name", "Test")
    gate.git("config", "user.email", "test@example.invalid")
    path = Path(gate.ITEMS) / "申請.md"
    for directory in (path.parent, gate.FORMAL, gate.CASE_MODEL.parent):
        directory.mkdir(parents=True)
    path.write_text(item(POLICY))

    def commit():
        gate.git("add", ".")
        gate.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "test")
        return gate.git("rev-parse", "HEAD").strip()

    return path, commit


def test_business_policy_requires_its_quint_domain(pr):
    """無関係なモデル、生成JSONの編集、表示段落の例外では業務ルールの変更を通さない。"""
    path, commit = pr
    base = commit()
    path.write_text(item(POLICY.replace("承認する。", "却下する。") + "\n\n" + DISPLAY))
    (gate.FORMAL / "audience.qnt").write_text("module audience {}")
    (gate.FORMAL / "cases.json").write_text('{"review.approveTest": []}')
    commit()
    with pytest.raises(ValueError, match="対応するQuint.*review.approveTest"):
        gate.check(base)


def test_implementation_only_policy_requires_category_reason_and_test(pr):
    """表示段落には理由と実装テストを求め、開発工程の指定は開発者の方針に限る。"""
    path, commit = pr
    base = commit()
    extra = path.with_name("画面.md")
    for invalid in (
        DISPLAY.replace("表示のみ：", ""),
        DISPLAY.replace("閉じた後の画面を検査する。", " "),
        DISPLAY.replace("test_banner", ""),
        DISPLAY.replace("表示のみ", "開発工程"),
        DISPLAY.replace("表示のみ", "運用実測"),
    ):
        extra.write_text(item(invalid))
        commit()
        with pytest.raises(ValueError, match="実装検証の区分と理由"):
            gate.check(base)
    extra.write_text(item(DISPLAY))
    commit()
    gate.check(base)
    extra.write_text(item(DISPLAY.replace("表示のみ", "開発工程")).replace("**利用者**", "**開発者**"))
    commit()
    gate.check(base)
    quality = item(DISPLAY.replace("表示のみ", "運用実測"))
    extra.write_text("# 品質目標　月間の運用実績を確認する\n" + quality.partition("\n")[2])
    commit()
    gate.check(base)


def test_removed_quint_policy_cannot_downgrade_to_display(pr):
    """既存の業務ルールを表示例外に置き換えたり要件ごと削除したりすると元のモデル差分が必要になる。"""
    path, commit = pr
    base = commit()
    for replacement in (DISPLAY, DISPLAY.replace("バナーを閉じる。", "申請を承認する。")):
        path.write_text(item(replacement))
        commit()
        with pytest.raises(ValueError, match="review.approveTest"):
            gate.check(base)
    path.unlink()
    commit()
    with pytest.raises(ValueError, match="review.approveTest"):
        gate.check(base)


def test_renamed_item_and_other_branch_use_merge_base(pr):
    """要件の改名や段落の並べ替えは許可し、相手ブランチだけのモデル更新を借用できない。"""
    path, commit = pr
    path.write_text(item(POLICY + "\n\n" + DISPLAY))
    base = commit()
    gate.git("checkout", "-qb", "target")
    (gate.FORMAL / "review.qnt").write_text("module review {}")
    target = commit()
    gate.git("checkout", "-qb", "proposal", base)
    renamed = path.rename(path.with_name("承認.md"))
    renamed.write_text(item(DISPLAY + "\n\n" + POLICY))
    commit()
    gate.check(target)
    renamed.write_text(renamed.read_text().replace("申請を承認", "申請を却下"))
    commit()
    with pytest.raises(ValueError, match="review.approveTest"):
        gate.check(target)


def test_referenced_run_requires_a_changed_history(pr, monkeypatch):
    """参照ケースの追加・既存操作の更新を認め、共通宣言や他の履歴だけの変更を拒否する。"""
    path, commit = pr
    model = gate.FORMAL / "review.qnt"

    # パッケージ単体テストではQuint CLIの出力境界に解析済みの宣言を渡す。
    def parse(command, **kwargs):
        if command[0] == gate.QUINT:
            _, _, source, _, output = command
            output.write_text(source.read_text())
            return subprocess.CompletedProcess(command, 0)
        return run(command, **kwargs)

    run = subprocess.run
    monkeypatch.setattr(subprocess, "run", parse)
    declarations = [
        {
            "qualifier": "run",
            "name": "approveTest",
            "expr": {"kind": "name", "name": "approve", "id": 1},
        },
        {"qualifier": "run", "name": "otherTest", "expr": {"value": 2}},
        {"qualifier": "val", "name": "safe", "expr": {"value": True}},
        {"qualifier": "action", "name": "step", "expr": {"value": 1}},
        {"qualifier": "action", "name": "approve", "expr": {"value": 1}},
    ]
    histories = {"review.approveTest": [{"status": "approved"}], "review.otherTest": [{"count": 2}]}

    def save():
        gate.CASE_MODEL.write_text("CASES = " + repr(histories))
        model.write_text(json.dumps({"modules": [{"name": "review", "declarations": declarations}]}))
        return commit()

    base = save()
    path.write_text(item(POLICY.replace("承認する。", "却下する。")))
    declarations.append({"name": "unused", "qualifier": "val", "expr": {"value": True}})
    declarations[0]["doc"] = "新しいコメント"
    declarations[0]["expr"]["id"] = 88
    declarations[1]["expr"]["value"] = 10
    declarations[2]["expr"]["value"] = False
    declarations[3]["expr"]["value"] = 2
    histories["review.otherTest"][0]["count"] = 10
    save()
    with pytest.raises(ValueError, match="review.approveTest"):
        gate.check(base)
    histories["review.approveTest"][0]["status"] = "rejected"
    save()
    with pytest.raises(ValueError, match="review.approveTest"):
        gate.check(base)
    histories["review.approveTest"][0]["status"] = "approved"
    declarations.append({"qualifier": "run", "name": "rejectTest", "expr": {"value": 3}})
    histories["review.rejectTest"] = [{"status": "rejected"}]
    path.write_text(item(POLICY.replace("review.approveTest", "review.approveTest review.rejectTest")))
    save()
    gate.check(base)
    path.write_text(item(POLICY.replace("承認する。", "却下する。")))
    declarations[4]["expr"]["value"] = 2
    save()
    with pytest.raises(ValueError, match="対応するQuint.*review.approveTest"):
        gate.check(base)
    histories["review.approveTest"][0]["status"] = "rejected"
    save()
    gate.check(base)


def test_removed_clause_requires_its_own_case_in_the_same_domain(pr, monkeypatch):
    """同じモデルの別方針を更新しても、削除した方針のケースに差分が必要になる。"""
    path, commit = pr
    other = "申請を却下する。\n\n> Quint review.rejectTest — 却下を観測する。"
    path.write_text(item(POLICY + "\n\n" + other))
    base = commit()
    path.write_text(item(other.replace("申請を却下", "再申請を却下")))
    commit()
    monkeypatch.setattr(gate, "model_changes", lambda _: lambda ref: ref == "review.rejectTest")
    with pytest.raises(ValueError, match="review.approveTest"):
        gate.check(base)


def test_new_model_and_invalid_reference_at_cli(pr, monkeypatch, capsys):
    """新しいモデルの宣言を差分として認め、不正な形式参照はCLIで理由を返して拒否する。"""
    path, commit = pr
    base = commit()
    path.write_text(item(POLICY.replace("承認する。", "審査する。")))
    (gate.FORMAL / "review.qnt").write_text("module review { run approveTest = true }")
    gate.CASE_MODEL.write_text(
        "CASES = " + repr({"review.approveTest": [{"approved": True}]})
    )
    commit()
    monkeypatch.setattr(gate, "model_declarations", lambda source, domain: {"approveTest": source})
    gate.check(base)
    path.write_text(item(POLICY.replace("review.approveTest", "review.safe")))
    commit()
    monkeypatch.setattr(sys, "argv", ["formal_changes", "--base", base])
    with pytest.raises(SystemExit) as error:
        runpy.run_path(gate.__file__, run_name="__main__")
    assert error.value.code == 1
    assert "Quintケースの指定が不正です: review.safe" in capsys.readouterr().err


def test_editorial_reason_is_scoped_to_existing_condition(pr):
    """文言修正の理由は指定した既存条件だけに有効で、次のPRには引き継がれない。"""
    path, commit = pr
    original = item("<!-- AC-01 -->\n" + POLICY)
    path.write_text(original)
    base = commit()
    changed = original.replace("申請を承認する。", "対象の申請を承認する。", 1)
    path.write_text(changed + "- 2026-11-29 AC-02 規則変更なし：主語を明記した。\n")
    commit()
    with pytest.raises(ValueError, match="review.approveTest"):
        gate.check(base)
    path.write_text(changed + "- 2026-11-29 AC-01 規則変更なし：対象を明記した。\n")
    second = commit()
    gate.check(base)
    path.write_text(path.read_text().replace("対象の申請を承認する。", "却下する。"))
    commit()
    with pytest.raises(ValueError, match="review.approveTest"):
        gate.check(second)


def test_model_change_requires_referencing_history(pr):
    """要件を変えずに参照モデルを変えると失敗し、別の要件への履歴追記では解除されない。"""
    path, commit = pr
    base = commit()
    (gate.FORMAL / "review.qnt").write_text("module review {}")
    commit()
    with pytest.raises(ValueError, match="変更履歴"):
        gate.check(base)
    path.write_text(path.read_text() + "- 2026-11-29 順序の探索を追加した。\n")
    commit()
    gate.check(base)


def test_condition_contains_multiple_paragraphs_and_list():
    """条件IDの下に説明と箇条書きを併記しても、続く複数の検証先を同じ条件に対応させる。"""
    body = item("<!-- AC-04 -->\n第一段落。\n\n- 第一条件\n- 第二条件\n\n" + POLICY)
    (condition,) = gate.clauses(body)
    assert condition.key == "AC-04" and "第一段落。" in condition.text
    assert condition.refs == {"review.approveTest"}


def test_requirement_id_survives_title_edit(pr):
    """表題を直しても登録済みの要件IDを変更した場合は拒否する。"""
    path, commit = pr
    original = item(POLICY).replace("\n", "\n<!-- REQ-777 -->\n", 1)
    path.write_text(original)
    base = commit()
    path.write_text(original.replace("REQ-777", "REQ-778"))
    commit()
    with pytest.raises(ValueError, match="既存の要件ID"):
        gate.check(base)
