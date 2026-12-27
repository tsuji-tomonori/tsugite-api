"""要件間の矛盾、テストの循環、区分の取りこぼしと反例の縮小を検査する。"""

from dataclasses import asdict
from pathlib import Path

import pytest

from tests.support.business_examples import INTERRUPTED, reference
from tests.support.decision_coverage import (
    AXES,
    EDGES,
    boundaries,
    matrix,
    mcdc,
    sequences,
    transition_pairs,
    witnesses,
)
from tests.support.decision_regression import generate, shrink
from tests.support.decision_space import (
    CALL,
    REVOKE,
    Call,
    Conflict,
    approvals,
    classification,
    compositions,
    defects,
    evaluate,
    intersect,
)
from tests.support.decision_witness import DRIVER, PROBE, SPEC, audit_sources


def test_authority_composition():
    """全条件を分類し、合流・取消・別環境・利用停止と提供期限を同じ前提で判定できる。"""
    rows = classification()
    assert rows and all(v and all(item["理由"] for item in v) for v in rows.values())
    assert evaluate(Call(suspended=True)) == 403, "[blocked-version]"
    assert evaluate(Call(status="pending", foreign=True)) == 403, "[foreign-grant]"
    report = compositions()
    assert report["入力数"] == 9216 and set(report["応答別件数"]) == {200, 403, 410}
    assert set(report["前提の充足例"]) <= rows.keys()
    reached = approvals()
    assert all(
        any(r["状態"]["finished"] and r["環境"] == e for r in reached) for e in ("production", "sandbox")
    )
    # 最終確認と取消の順序未確定のときは片方に決め打ちしない。
    assert intersect({CALL: {200, 403}, REVOKE: {200, 403}}, Call()) == {200, 403}
    with pytest.raises(Conflict) as error:
        intersect({CALL: {200}, REVOKE: {403}, "不要": {200, 403}}, Call())
    assert error.value.detail["条件"] == {CALL: [200], REVOKE: [403]}
    assert [x["種類"] for x in defects()] == [
        "矛盾",
        "未分類入力",
        "必須判定が未決",
        "環境間干渉",
        "承認遷移不一致",
    ]


def test_example_independence():
    """独立例と実装の共通判定、実測のコピー、転送検査の削除、固定化、早期終了と境界の差し替えを拒否する。"""
    spec, driver, probe = [Path(p).read_text() for p in (SPEC, DRIVER, PROBE)]
    audit_sources(spec, driver, probe)
    for source, original, altered, reason in (
        (
            SPEC,
            "from dataclasses import dataclass",
            "from app.authorization.invocation import authorize",
            "本番",
        ),
        (SPEC, "result = Outcome(201", "result = shared_decision(201", "出所"),
        (DRIVER, "observed.forwarded == model.forwarded", "True", "必須検査式"),
        (DRIVER, 'gateway, "dispatch", record', 'gateway, "dispatch", lambda *_: True', "転送観測"),
        (PROBE, "predicted, observed, expected)", "observed, observed, expected)", "分離"),
        (PROBE, "model = from_model(scenario)", "model = from_model(scenario)\n    return", "return"),
        (PROBE, "(-1, 0, 1)", "(-1, -1, 1)", "境界"),
    ):
        files = {SPEC: spec, DRIVER: driver, PROBE: probe}
        assert original in files[source]
        files[source] = files[source].replace(original, altered)
        try:
            audit_sources(*files.values())
        except ValueError as error:
            assert reason in str(error)
        else:
            assert False, "[probe-independence]"


def test_coverage_requires_real_inputs():
    """境界一致を削り、拒否入力を成功例で置換し、最後の遷移を省いた事実を件数に依存せず検出する。"""
    deadline = {
        (valid, i): (200 if i < 0 else 410) if valid else 403
        for valid in (True, False)
        for i in (-1, 0, 1)
    }
    assert len(boundaries(deadline)) == 6
    del deadline[True, 0]
    try:
        boundaries(deadline)
    except ValueError as error:
        assert "時点" in str(error)
    else:
        assert False, "[boundary-missing]"
    for condition in AXES:
        seen = dict(matrix(condition))
        pairs = mcdc(condition, seen)
        assert len(pairs) == len(AXES[condition])
        first, second = next(iter(pairs.values()))
        seen[first] = seen[second]
        with pytest.raises(ValueError, match="判定結果"):
            mcdc(condition, seen)
        del seen[first]
        with pytest.raises(ValueError, match="未観測"):
            mcdc(condition, seen)
    history = []
    for path in sequences():
        status = "absent"
        run = []
        for step in path:
            outcome = EDGES[status][step]
            run.append({"operation": step, "observed": asdict(outcome)})
            status = outcome.stored
        history.append(run)
    assert len(transition_pairs(history)) == len(witnesses()) == 27
    with pytest.raises(ValueError, match="未観測の遷移対"):
        transition_pairs([*history[:-1], history[0]])
    with pytest.raises(ValueError, match="未観測の遷移対"):
        transition_pairs([run[:-1] for run in history])


def test_shortened_case_keeps_approval():
    """最初の違反を再現しない接頭列を除外し、必要な承認を含む同じ入力から同じpytestを生成する。"""
    operations = tuple(op for op, _ in INTERRUPTED)

    def violation(path):
        try:
            return path[-1] == "revokeBeforeForward" and reference(path)[-1].http == 403
        except ValueError:
            return False

    minimal = shrink(
        ("invoke", "apply", "invoke", "approve", "invoke", "revokeBeforeForward"), violation
    )
    assert minimal == operations, "[minimal-replay]"
    name, source = generate(minimal)
    assert (name, source) == generate(operations)
    assert "forwarded" in source and "stored" in source
    compile(source, name, "exec")
    with pytest.raises(ValueError, match="再現しない"):
        shrink(("invoke",), violation)


def test_revoke_cannot_be_misattributed():
    """取消の再生で確定した別取引だけを取り分け、成功応答や他の操作への混入を拒否する。"""
    from tests.support.operation_contract import observe

    node = "packages/backend/tests/test_decision_replay.py::test_business_examples"
    statement = {
        "id": "s",
        "outcome": "commit",
        "origin": "tests/support/decision_replay.py:12:revoke_during_read",
    }
    record = {
        "test": node + "[interrupt]",
        "status": 403,
        "route": "GET /api/invoke/{key}",
        "sql": [statement],
        "competing": [{"table": "access_rights"}],
        "changes": [],
        "read": {},
    }
    args = ({"s": "UPDATE access_rights SET status=? WHERE id=?"}, {"s": "U access_rights"}, set())
    assert observe(record, *args) == (set(), [], 0)
    for bad in (
        {"test": node + "[control]"},
        {"status": 200},
        {"sql": [dict(statement, origin="app.py:1:revoke_during_read")]},
    ):
        try:
            observe({**record, **bad}, *args)
        except ValueError as exc:
            assert "外部取消" in str(exc)
        else:
            assert False, "[external-revocation]"
