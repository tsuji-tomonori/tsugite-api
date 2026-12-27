"""移行中の版前進、保存対象の欠落、再実行や証跡の未完了が成功にならないことを検査する。"""

from dataclasses import replace

import pytest

from tests.support.migration_report import VERSION, changes, recovery_class, validate_trials
from tests.support.migration_resumption import classify, verify_conversion
from tests.support.migration_state import State, verify_state


def test_saved_rows_and_conversion():
    """旧履歴の消失・二重投入・列だけの追加・旧値の上書きがある場合は移行済みにしない。"""
    keys = [{"id": i, "name": "同名"} for i in range(3)]
    history = [{"id": i, "at": 10 + i} for i in range(3)]
    prior = State(
        (), (), {"api_keys": keys, "audit_events": history, "alembic_version": [{"version_num": "004"}]}
    )
    filled = [{**row, "created": 1700000000} for row in keys]
    current = replace(
        prior,
        rows={
            **prior.rows,
            "api_keys": filled,
            "alembic_version": [{"version_num": "005"}],
            "credential_rules": [],
        },
    )
    assert verify_conversion(prior, current, "005") == [
        "api_keys.created 未設定時のみ移行時刻",
        "credential_rules 空表",
    ]
    for damage in (
        {"audit_events": history[:-1]},
        {"api_keys": [filled[0], filled[0], filled[2]]},
        {"api_keys": [{**row, "created": None} for row in keys]},
        {"api_keys": [*filled[:2], {**filled[2], "name": "別名"}]},
        {"credential_rules": [{"id": "重複"}]},
    ):
        damaged = replace(current, rows=current.rows | damage)
        with pytest.raises(ValueError, match="行差"):
            verify_state(damaged, current, "退避復元")
        try:
            verify_conversion(prior, damaged, "005")
        except ValueError as exc:
            assert "005" in str(exc)
        else:
            assert False, "[migration-saved-rows]"
    with pytest.raises(ValueError, match="分類"):
        classify("DELETE FROM audit_events")
    with pytest.raises(ValueError, match="不明"):
        recovery_class("未調査")
    with pytest.raises(ValueError, match="先行"):
        changes([VERSION, "CREATE TABLE IF NOT EXISTS assets"], "upgrade", {})


def test_migration_evidence_requires_both_edges():
    """確定前の公開、再適用後の差異、片側だけの停止試験や誤った手順を拒否する。"""
    a, b = "a" * 64, "b" * 64
    prior = {
        "position": 0,
        "edge": "before",
        "step": VERSION,
        "class": "可逆",
        "complete": False,
        "change": {"columns": [], "indexes": [], "rows": {}},
        "expected_partial": a,
        "state": a,
        "expected": b,
        "observed": b,
        "reapplied": b,
        "version": ["004"],
        "action": "同じ版へ再開",
        "result": "再開・再適用とも一致",
    }
    after = dict(
        prior,
        edge="after",
        complete=True,
        expected_partial=b,
        state=b,
        version=["005"],
        action="確定確認後の再適用",
    )
    args = [a, b, "004", "005", "upgrade"]
    validate_trials([prior, after], [VERSION], *args)
    with pytest.raises(ValueError, match="停止位置"):
        validate_trials([prior], [VERSION], *args)
    for damage in (
        {"complete": True},
        {"version": ["005"]},
        {"class": "不明"},
        {"edge": "after"},
        {"reapplied": a},
        {"state": b},
        {"action": "破棄"},
        {"observed": None},
    ):
        try:
            validate_trials([prior | damage, after], [VERSION], *args)
        except ValueError as exc:
            assert "005" in str(exc)
        else:
            assert False, "[migration-evidence]"
