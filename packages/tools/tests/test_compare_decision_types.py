"""型検査回帰ゲートが無関係な診断を検出として扱わないことを確認する。"""

import json
from pathlib import Path
from subprocess import CompletedProcess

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
        pytest.param("ty", "invalid-argument-type", marks=pytest.mark.case_detail("tyの引数型違反")),
        pytest.param("mypy", "arg-type", marks=pytest.mark.case_detail("mypyの引数型違反")),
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


@pytest.mark.parametrize(
    "checker",
    [
        pytest.param("Pyright", marks=pytest.mark.case_detail("JSONのゼロ起点の行と規則名を照合する")),
        pytest.param("ty", marks=pytest.mark.case_detail("GitLab形式の行と規則名を照合する")),
        pytest.param(
            "mypy", marks=pytest.mark.case_detail("JSON Linesの注記を除き、エラー行と規則名を照合する")
        ),
    ],
)
def test_diagnostic_output_counts_only_matching_file_and_rule(tmp_path, monkeypatch, checker):
    """各検査器の実際の出力形式を読み、対象ファイル・行・規則が一致した診断だけを数える。"""
    target = tmp_path / "probe.py"
    other = tmp_path / "normal.py"
    pyright = {
        "summary": {"filesAnalyzed": 2},
        "generalDiagnostics": [
            {
                "file": str(target),
                "range": {"start": {"line": 6}},
                "rule": "reportAttributeAccessIssue",
                "message": "no member",
            }
        ],
    }
    ty = [
        {
            "location": {"path": str(target), "positions": {"begin": {"line": 7}}},
            "check_name": "missing-attribute",
            "description": "no member",
        }
    ]
    outputs = {
        "Pyright": json.dumps(pyright),
        "ty": json.dumps(ty),
        "mypy": "\n".join(
            json.dumps(
                {
                    "file": str(target),
                    "line": 7,
                    "severity": severity,
                    "code": "attr-defined",
                    "message": "no member",
                }
            )
            for severity in ("error", "note")
        ),
    }
    monkeypatch.setattr(
        comparison.subprocess, "run", lambda *a, **kw: CompletedProcess(a, 1, outputs[checker])
    )
    reports = comparison.diagnostics(checker, [], [target, other])
    assert reports[other] == []
    assert len(reports[target]) == 1
    assert comparison.relevant(checker, "encoding_attribute", reports[target], {7})
    assert not comparison.relevant(checker, "encoding_attribute", reports[target], {8})
    assert not comparison.relevant(checker, "path", reports[target], {7})


def test_upstream_uses_same_interpreter_without_local_stubs(tmp_path, monkeypatch):
    """配布元と補完後を同一環境で比較し、配布元用設定から補完スタブだけを除く。"""
    monkeypatch.setattr(comparison.subprocess, "check_output", lambda *a, **kw: "/decision/python\n")
    upstream = comparison.commands(tmp_path, upstream=True)
    local = comparison.commands(tmp_path, upstream=False)
    for group in (upstream, local):
        assert group["mypy"][group["mypy"].index("--python-executable") + 1] == "/decision/python"
    config = json.loads((tmp_path / "pyrightconfig.json").read_text())
    assert not list(Path(config["stubPath"]).iterdir())
    assert Path(config["venvPath"]) == Path(comparison.PROJECT).resolve()
    for filename in ("mypy.ini", "ty.toml"):
        assert "typings" not in (tmp_path / filename).read_text()
    assert "--config-file" not in local["ty"]
