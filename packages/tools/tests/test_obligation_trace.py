"""要件と実行証跡の対応を壊したときに検査が失敗することを確かめる。"""

from dataclasses import replace

import pytest

from packages.tools.design import obligation_trace as trace
from tests.support import obligation_trace as replay


def observations():
    return [
        trace.Evidence(
            "head",
            node,
            (claim.assertions,) * (7 if claim == trace.ADMIN else 1),
            frozenset({mutation.source}),
            (trace.Statement(mutation.source, f"SELECT id FROM {claim.table}"),),
        )
        for node, (claim, mutation) in trace.bindings().items()
    ]


def test_trace_both_directions():
    """二つの安定IDから検査結果を引き、SQLと変更ファイルから該当条件だけを逆引きできる。"""
    admin, handoff = observations()
    actual = trace.report("head", [admin, handoff], set(handoff.sources), set())
    assert "SELECT id FROM directory_tree` → REQ-066/AC-01/administrators.handoverTest" in actual
    assert "SELECT id FROM access_rights` → REQ-027/AC-01/grants.handoffTest" in actual
    assert "変更影響　packages/backend/src/app/apis/consumer/gateway.py" in actual
    assert "XL-06 → REQ-027/AC-01" in actual
    assert "tests.support.obligation_trace" in (trace.ROOT / "tests/formal/check.sh").read_text()


def test_trace_rejects_missing_checks_and_foreign_results():
    """同じ関数の別操作で検査しても削除した検査式や別のコミットの結果を補えない。"""
    admin, handoff = observations()
    missing = replace(handoff, steps=(handoff.steps[0][:1],))
    with pytest.raises(ValueError, match="REQ-027.*未実行.*upstream"):
        trace.report("head", [admin, missing], set(), set())
    with pytest.raises(ValueError, match="REQ-066.*操作数"):
        trace.report("head", [replace(admin, steps=admin.steps[:-1]), handoff], set(), set())
    with pytest.raises(ValueError, match="REQ-066.*未実行"):
        trace.report("head", [replace(admin, steps=(*admin.steps[:-1], ())), handoff], set(), set())
    with pytest.raises(ValueError, match="REQ-066.*SHA"):
        trace.report("head", [replace(admin, commit="old"), handoff], set(), set())
    with pytest.raises(ValueError, match="REQ-027.*実行結果"):
        trace.report("head", [admin, replace(handoff, results=())], set(), set())
    with pytest.raises(ValueError, match="選択漏れ.*REQ-027"):
        trace.report("head", [admin], set(), set())
    with pytest.raises(ValueError, match="重複"):
        trace.report("head", [admin, admin], set(), set())


def test_trace_rejects_wrong_policy_and_ddl(monkeypatch):
    """既存の別条件への付け替えと、表仕様を伴わない移行処理だけの変更を拒否する。"""
    with pytest.raises(ValueError, match="REQ-027.*access_rights.*DDL"):
        trace.report(
            "head",
            observations(),
            {"packages/database/migrations/versions/v001_catalog.py"},
            {"access_rights"},
        )
    wrong = replace(trace.ADMIN, condition="REQ-066/AC-02")
    monkeypatch.setattr(trace, "CLAIMS", (wrong, trace.HANDOFF))
    with pytest.raises(ValueError, match="REQ-066/AC-02.*Quint"):
        trace.bindings()


def test_trace_rejects_unregistered_writer(tmp_path, monkeypatch):
    """APIから到達しない更新関数を追加すると主張と更新元を特定して拒否する。"""
    (tmp_path / "worker.py").write_text(
        "from tsugite_db.models import Access\ndef background(db):\n    db.add(Access())\n"
    )
    index = replay.SourceIndex([tmp_path])
    monkeypatch.setattr(replay, "SourceIndex", lambda: index)
    monkeypatch.setattr(replay, "catalog", lambda demo: ({}, {}))
    with pytest.raises(ValueError, match="REQ-027.*未登録.*worker.background"):
        replay.inventory(trace.bindings())
