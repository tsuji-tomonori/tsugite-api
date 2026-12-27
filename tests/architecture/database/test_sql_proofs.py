"""発行SQLから命題への変換、実DBの反例、入力が変わった証跡の失効を確認する。"""

from copy import deepcopy
from xml.etree import ElementTree

import pytest

from tests.formal.proofs import sql_check, sql_input, sql_lean, sql_regression, sql_replay
from tests.formal.proofs.verify import digest

HOLDERS = (
    "SELECT access_rights.project, access_rights.subject FROM access_rights "
    "WHERE access_rights.asset_id = ? AND access_rights.environment = ? AND access_rights.status = ?"
)
REVOKE = (
    "UPDATE access_rights SET status=?, revision=? "
    "WHERE access_rights.id = ? AND access_rights.revision = ?"
)
RULES = (
    "SELECT scoped_operation_rules.asset_id, scoped_operation_rules.environment, "
    "scoped_operation_rules.project, scoped_operation_rules.subject, scoped_operation_rules.ops, "
    "scoped_operation_rules.revision FROM scoped_operation_rules JOIN access_rights "
    "ON access_rights.asset_id = scoped_operation_rules.asset_id AND access_rights.project = scoped_operation_rules.project "
    "AND access_rights.environment = scoped_operation_rules.environment WHERE scoped_operation_rules.asset_id = ? "
    "AND scoped_operation_rules.subject = ? AND scoped_operation_rules.project IN (?) "
    "AND access_rights.status = ? AND access_rights.subject IS NULL "
    "ORDER BY scoped_operation_rules.project, scoped_operation_rules.environment"
)


def test_sql_translation():
    """型、引数の順序、対応できない述語の変更を主張付きで拒否し、実SQLの条件を命題に残す。"""
    event = dict(
        id=digest(HOLDERS)[:20],
        arity=3,
        batch=1,
        literal=False,
        bindings=[
            ["asset_id_1", "VARCHAR(32)"],
            ["environment_1", "VARCHAR(16)"],
            ["status_1", "VARCHAR(16)"],
        ],
    )
    plan = sql_input.translate("holders", HOLDERS, event)
    actual, _ = sql_lean.expression("holders", plan)
    assert "a.environment = env" in actual and "a.status = approved" in actual, "[sql-predicate]"
    altered = HOLDERS.replace("environment", "status")
    changed, _ = sql_lean.expression("holders", sql_input.parse(altered))
    assert "a.status = env" in changed and "a.environment = env" not in changed
    for value in (
        dict(literal=True),
        dict(arity=2),
        dict(batch=2),
        dict(bindings=[event["bindings"][0], *reversed(event["bindings"][1:])]),
        dict(bindings=[["asset_id_1", "INTEGER"], *event["bindings"][1:]]),
    ):
        try:
            sql_input.translate("holders", HOLDERS, event | value)
        except ValueError as error:
            assert "REQ-028/AC-06" in str(error)
        else:
            assert False, "[sql-bindings]"
    for sql in (
        HOLDERS + " LIMIT ?",
        HOLDERS.replace(" AND ", " OR "),
        HOLDERS + "; SELECT ?",
        RULES.replace("IS NULL", "= NULL"),
        RULES.replace(" JOIN ", " LEFT JOIN "),
    ):
        with pytest.raises(ValueError, match="REQ-028/AC-06"):
            sql_input.translate("holders", sql, event | {"id": digest(sql)[:20]})
    with pytest.raises(ValueError, match="対象の発行SQL"):
        sql_input.select({"records": []})


def test_sql_database_examples():
    """実DBだけの欠陥と変換だけの欠陥を区別し、結合の重複、取消時の禁止列と版競合を照合する。"""
    inputs = {
        name: dict(sql=sql, plan=sql_input.parse(sql))
        for name, sql in (("holders", HOLDERS), ("rules", RULES), ("revoke", REVOKE))
    }
    with sql_replay.isolated("sqlite://") as (conn, version):
        assert version
        for name, row in inputs.items():
            result = sql_replay.compare(conn, row, name, 0, sql_replay.seed())
            assert result["model"] == result["expected"] == result["observed"], "[sql-replay]"
        assert result["observed"]["changed"] == {"a/p/dev": ["revision", "status"]}
        counts = {
            "environment": [2, 2, 3],
            "translation": [2, 3, 2],
            "duplicates": [2, 2, 4],
            "null": [2, 2, 1],
            "stale": [0, 0, 1],
        }
        for defect, numbers in counts.items():
            name, i, *_ = sql_replay.DEFECTS[defect]
            result = sql_replay.compare(conn, inputs[name], name, i, sql_replay.seed(), defect)
            assert [result[k]["count"] for k in ("expected", "model", "observed")] == numbers, (
                "[sql-defect]"
            )
            assert sql_regression.witness(defect, result), "[sql-witness]"
            swapped = {**result, "model": result["observed"], "observed": result["model"]}
            assert not sql_regression.witness(defect, swapped), "[sql-witness]"
            minimal = sql_regression.reduce_case(conn, inputs, defect)
            assert sum(map(len, minimal.values())) <= 3
            reduced = sql_replay.compare(conn, inputs[name], name, i, minimal, defect)
            assert sql_regression.witness(defect, reduced)


def test_sql_receipts(monkeypatch):
    """対象SQL、DDL、変換器の変更や、両DBの片方だけの成功、狙っていない失敗を検出する。"""
    with pytest.raises(ValueError, match="SHA"):
        sql_check.context({"commit": "different", "passed": True}, "current")
    identity = {"inputs": {"id": 1}, "ddl": {"table": 2}, "hashes": {"source": 3}}
    monkeypatch.setattr(sql_check, "context", lambda execution, commit: (identity, {}))
    for key in identity:
        stale = deepcopy(identity)
        stale[key] = {}
        try:
            sql_check.link({"identity": stale, "proofs": {}, "databases": {}}, {}, "current", {}, {})
        except ValueError as exc:
            assert "古い" in str(exc), "[sql-expiry]"
        else:
            assert False, "[sql-expiry]"
    with pytest.raises(ValueError, match="実DB"):
        sql_check.validate_databases({"databases": {"sqlite": {}}})
    cases = [ElementTree.Element("testcase", name="test_" + name) for name in sql_replay.DEFECTS]
    assert sql_regression.targeted(cases, 0, False)
    assert not sql_regression.targeted(cases[:-1], 0, False)
    for test, name in zip(cases, sql_replay.DEFECTS, strict=True):
        ElementTree.SubElement(test, "failure", message=f"[sql-{name}]")
    assert sql_regression.targeted(cases, 1, True)
    assert not sql_regression.targeted(cases, 2, True)
    cases[0].find("failure").set("message", "timeout")
    assert not sql_regression.targeted(cases, 1, True), "[sql-failure]"
