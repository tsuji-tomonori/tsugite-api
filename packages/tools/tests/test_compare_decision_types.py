"""型検査回帰ゲートが無関係な診断を検出として扱わないことを確認する。"""

from pathlib import Path

import pytest

from packages.tools.testing import compare_decision_types as comparison


def test_mutate_requires_unique_anchor(tmp_path):
    """正常コードを変更せず、一時コピーの変更行を記録して重複する置換元を拒否する。"""
    source = "\n    tokenizer.enable_truncation(max_length=192)\n"
    target = tmp_path / "mutation.py"
    assert comparison.mutate(source, target, "tokenizer_argument") == 2
    assert target.read_text(encoding="utf-8") == source.replace("192", '"192"')
    with pytest.raises(ValueError, match="置換箇所"):
        comparison.mutate(source * 2, target, "tokenizer_argument")


@pytest.mark.parametrize(
    ("checker", "rule"),
    [
        pytest.param(
            "Pyright", "reportArgumentType", marks=pytest.mark.case_detail("Pyrightの引数型違反")
        ),
        pytest.param(
            "ty", "invalid-argument-type", marks=pytest.mark.case_detail("tyの引数型違反")
        ),
        pytest.param(
            "mypy", "[arg-type]", marks=pytest.mark.case_detail("mypyの引数型違反")
        ),
    ],
)
def test_relevant_diagnostic_requires_rule_and_line(checker, rule):
    """期待する行と診断種別が一致する場合だけ検出済みとして数える。"""
    assert comparison.relevant(checker, "tokenizer_argument", [(7, rule)], {7})
    assert not comparison.relevant(checker, "tokenizer_argument", [(8, rule)], {7})
    assert not comparison.relevant(checker, "tokenizer_argument", [(7, "missing-import")], {7})


def test_regression_fails_on_missing_diagnostic(monkeypatch):
    """チェッカーが全ファイルを成功扱いしても、変異を見逃したらゲートを失敗させる。"""
    monkeypatch.setattr(comparison, "commands", lambda *_: {"Pyright": []})
    monkeypatch.setattr(
        comparison,
        "diagnostics",
        lambda _checker, _command, paths: {Path(path).resolve(): [] for path in paths},
    )
    monkeypatch.setattr(comparison.subprocess, "run", lambda *args, **kwargs: None)
    with pytest.raises(RuntimeError, match="tokenizer_argument"):
        comparison.compare(require_detection=True)
