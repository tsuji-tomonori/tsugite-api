"""月額費用の境界と、費用・速度・成功率を同時に満たす実測値の選択を確認する。"""

import json
import sys
import tomllib
from decimal import Decimal

from packages.tools.operations import performance_budget as budget


def test_monthly_performance_budget():
    """標準構成の上限件数が税込500円に収まり、もう1件で予算を超える。"""
    profile = tomllib.loads(budget.PROFILE.read_text(encoding="utf-8"), parse_float=Decimal)
    result = budget.capacity(profile)
    assert result["monthly_base_yen"] == Decimal("316.80")
    assert result["yen_per_call"] == Decimal("0.011748")
    assert result["max_calls"] == 15594
    assert result["estimated_yen"] <= 500 < result["estimated_yen"] + result["yen_per_call"]
    profile["monthly"]["other_usd"] = [1, 3]
    result = budget.capacity(profile)
    assert result["max_calls"] == 0
    assert not result["base_within_budget"]


def test_measured_performance_budget(monkeypatch, tmp_path, capsys):
    """予算・p95・成功率・母数を満たす試行だけから最大の成功件数毎秒を表示する。"""
    base = {
        "elapsed_seconds": 100,
        "durations_ms": [1000] * 950 + [1500] * 50,
        "failures": 5,
        "variable_yen": 10,
    }
    samples = [
        base,
        base | {"elapsed_seconds": 200},
        base | {"elapsed_seconds": 10, "failures": 6},
        base | {"elapsed_seconds": 10, "durations_ms": [1000] * 949 + [1500] * 51},
        base | {"elapsed_seconds": 10, "variable_yen": 12},
        base | {"elapsed_seconds": 10, "durations_ms": [10] * 999},
    ]
    path = tmp_path / "samples.json"
    path.write_text(json.dumps(samples), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["budget", "--samples", str(path)])
    budget.main()
    assert json.loads(capsys.readouterr().out)["measured_success_rps"] == "9.95"
    monkeypatch.setattr(sys, "argv", ["budget"])
    budget.main()
    assert json.loads(capsys.readouterr().out)["measured_success_rps"] is None
