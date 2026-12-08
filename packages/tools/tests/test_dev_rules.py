"""開発要件の検査登録と実行結果が一致した場合だけ、ルールを完了と判定する。"""

import ast
from pathlib import Path

import pytest

from packages.tools.testing import dev_rules


def test_development_rule_results(tmp_path):
    """登録した全検査の成功を必要とし、失敗・スキップ・未収集を証跡に区別して残す。"""
    node = "tests/test_example.py::test_result"
    item = dev_rules.Rule(Path("dev-rule/DEV-001.md"), "実行結果が一致する。", (node,))
    xml = tmp_path / "out.xml"
    for contents, expected in (
        ("", True),
        ("<skipped/>", False),
        ("<error/>", False),
        ("<failure/>", False),
    ):
        xml.write_text(
            f'<testsuite><testcase file="tests/test_example.py" name="test_result[first]">{contents}</testcase></testsuite>'
        )
        passed, report = dev_rules.summarize([item], xml, "abc")
        assert passed is expected
        assert node in report and "DEV-001" in report and "abc" in report
    xml.write_text(
        '<testsuite><testcase file="tests/test_example.py" name="test_result"><properties><property name="対象件数" value="0"/></properties></testcase></testsuite>'
    )
    passed, report = dev_rules.summarize([item], xml, "abc")
    assert passed and "検査対象 0 件" in report
    xml.write_text("<testsuite/>")
    passed, report = dev_rules.summarize([item], xml, "abc")
    assert not passed and "未収集" in report


def test_development_rule_registration(tmp_path, monkeypatch):
    """開発要件の重複した検査、欠番、壊れた参照を拒否し、実行結果の保存まで確認する。"""
    directory = tmp_path / "dev-rule"
    directory.mkdir()
    path = directory / "DEV-001.md"
    source = tmp_path / "test_example.py"
    source.write_text("def test_value():\n    assert 1 + 2 == 3\n")
    good = "# 演算結果が一致する。\n\n## 判定ツール\n\n- `test_example.py::test_value`\n"
    path.write_text(good)
    assert len(dev_rules.rules(tmp_path)) == 1
    for text in (
        good + good.splitlines(keepends=True)[-1],
        good.replace("test_example.py", "missing.py"),
        "",
    ):
        path.write_text(text)
        with pytest.raises(ValueError, match="検査|判定ツール|pytest"):
            dev_rules.rules(tmp_path)
    path.write_text(good)
    path.rename(directory / "DEV-002.md")
    with pytest.raises(ValueError, match="欠落"):
        dev_rules.rules(tmp_path)
    (directory / "DEV-002.md").rename(path)
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "test",
        ],
        cwd=tmp_path,
        check=True,
    )
    monkeypatch.setattr(dev_rules, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["dev_rules", "--output", str(tmp_path / "results")])
    assert dev_rules.main() == 0
    assert "合格 1 件" in (tmp_path / "results/results.md").read_text()


def test_architecture_checks_have_development_rules():
    """アーキテクチャテストを追加したら、その検査に対応する完了条件を登録する。"""
    root = dev_rules.ROOT
    registered = {check for rule in dev_rules.rules(root) for check in rule.checks}
    missing = [
        f"{path.relative_to(root)}::{node.name}"
        for path in sorted((root / "tests/architecture").rglob("test_*.py"))
        for node in ast.parse(path.read_bytes()).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
        and f"{path.relative_to(root)}::{node.name}" not in registered
    ]
    assert not missing, "対応するdev-ruleに判定ツールを登録してください：" + "、".join(missing)
