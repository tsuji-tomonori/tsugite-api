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


def test_monthly_observations_and_final_invoice(tmp_path, monkeypatch, capsys):
    """月途中、欠測、試行なし、請求未確定と、タイムアウトを含む実績の境界を区別する。"""
    from datetime import UTC, datetime

    import pytest

    profile = tomllib.loads(budget.PROFILE.read_text(), parse_float=Decimal)
    attempts, invoice = tmp_path / "attempts.csv", tmp_path / "invoice.csv"
    attempts_header = "started_at,environment,observation,attempt_id,duration_ms,outcome,status\n"
    invoice_header = "month,status,scope,reference,total_yen\n"
    source = "2026-12-01T09:00:00+09:00,production,tokyo-cloudfront-standard-sample,"
    lines = [source + f"{i},1000,expected,200\n" for i in range(199)] + [
        source + "timeout,8000,timeout,\n"
    ]
    attempts.write_text(
        attempts_header + "".join(lines) + source.replace("12-01", "11-30") + "other,2000,timeout,\n"
    )
    invoice.write_text(
        invoice_header + "2026-12,estimated,tsugite-tax-and-shared-included,estimate,300\n"
    )

    def result(count=200, now=datetime(2027, 1, 1, tzinfo=UTC)):
        return budget.monthly_result(profile, "2026-12", "production", attempts, count, invoice, now)

    final = result()
    assert (final["observed_attempts"], final["p95_ms"], final["availability_percent"]) == (
        200,
        1000,
        Decimal("99.5"),
    )
    assert (final["p95_result"], final["availability_result"], final["cost_result"]) == (
        "達成",
        "達成",
        "請求未確定",
    )
    assert result(now=datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC))["measurement"] == "月途中"
    assert result(count=201)["availability_result"] == "欠測"
    assert result(count=None)["p95_result"] == "欠測"
    invoice.write_text(invoice_header + "2026-12,final,tsugite-tax-and-shared-included,invoice-12,500\n")
    assert result()["cost_result"] == "達成"
    invoice.write_text(invoice.read_text().replace(",500", ",501"))
    assert result()["cost_result"] == "未達"
    attempts.write_text(attempts_header + "".join(lines).replace("1000,expected", "1001,unexpected"))
    assert (result()["p95_result"], result()["availability_result"]) == ("未達", "未達")
    attempts.write_text(attempts_header + "".join(lines).replace("expected,200", "expected,429", 1))
    assert result()["availability_result"] == "未達"
    attempts.write_text(attempts_header + lines[0] * 2)
    with pytest.raises(ValueError, match="重複"):
        result()
    attempts.write_text(attempts_header)
    assert result(count=0)["p95_result"] == "試行0件"
    monkeypatch.setattr(sys, "argv", ["budget", "--month", "2020-12", "--environment", "production"])
    budget.main()
    assert json.loads(capsys.readouterr().out)["measurement"] == "欠測"
