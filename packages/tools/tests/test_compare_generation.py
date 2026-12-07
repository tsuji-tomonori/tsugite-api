"""商品OpenAPI生成の同条件比較と結果不一致時の扱いを検証する。"""

import subprocess

import pytest

from packages.tools.operations import compare_generation


def test_paired_measurements():
    """すべての試行で方向と判定幅が揃う場合だけ改善・悪化を報告する。"""
    compare = compare_generation.compare
    assert compare([100, 200], [95, 180], 5) == ("改善", [5, 10])
    assert compare([100, 200], [105, 220], 5) == ("悪化", [-5, -10])
    assert compare([100, 200], [75, 205], 5)[0] == "判定保留"
    for baseline, candidate in (
        ([1], [1]),
        ([1, 2], [1]),
        ([1, 0], [1, 2]),
        ([1, float("nan")], [1, 2]),
    ):
        with pytest.raises(ValueError, match="試行数|測定時間"):
            compare(baseline, candidate, 5)


def test_generation_rejects_changed_conditions(tmp_path, monkeypatch, capsys):
    """実行順、同一生成器、出力差異、入力や依存の差、未完走での判定を確認する。"""
    left, right = tmp_path / "left", tmp_path / "right"
    lock = {left: "lock", right: "lock"}

    def git(command, *, cwd, **kwargs):
        return b"" if "status" in command else f"sha\nsource\n{lock[cwd]}\ngenerator\n"

    monkeypatch.setattr(compare_generation, "check_output", git)
    order = []
    outputs = {left: (3, "digest"), right: (3, "digest")}

    def measure(directory):
        order.append(directory)
        return 10 if directory == left else 5, outputs[directory]

    monkeypatch.setattr(compare_generation, "measure", measure)
    compare_generation.run((left, right), 2, 5)
    assert order == [left, right, right, left, left, right]
    assert "判定保留（生成器が同一）" in capsys.readouterr().out
    for output in ((3, "changed"), (2, "digest")):
        outputs[right] = output
        with pytest.raises(ValueError, match="処理件数"):
            compare_generation.run((left, right), 2, 5)
    lock[right] = "changed"
    with pytest.raises(ValueError, match="依存ロック"):
        compare_generation.run((left, right), 2, 5)
    lock[right] = "lock"

    def failed(directory):
        raise subprocess.CalledProcessError(1, "生成")

    monkeypatch.setattr(compare_generation, "measure", failed)
    with pytest.raises(SystemExit, match="1"):
        compare_generation.main([str(left), str(right)])
    assert "判定 改善" not in capsys.readouterr().out
