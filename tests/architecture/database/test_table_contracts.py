"""各物理テーブルの形式仕様と、変更提案で必須の検証経路を照合する。"""

from pathlib import Path

import yaml
from tsugite_db.design_names import design_tables

from ..core.project import ROOT


def test_each_physical_table_has_one_model():
    """業務テーブルと移行版管理テーブルに同名のQuint仕様が一つずつある。"""
    expected = {table.name for table, _ in design_tables()}
    specs = (ROOT / "tests/formal/tables").glob("*.qnt")
    assert {path.stem for path in specs} == expected


def test_table_verification_blocks_merge():
    """全表のモデル検査、移行の往復とCRUD観測の失敗が変更提案の合否に伝わる。"""
    jobs = yaml.load(
        (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )["jobs"]
    job = jobs["table-contracts"]
    assert "if" not in job and "continue-on-error" not in job
    commands = [
        step["run"]
        for step in job["steps"]
        if "run" in step and "if" not in step and "continue-on-error" not in step
    ]
    for required in (
        "tests.formal.tables.changes",
        "bash tests/formal/tables/check.sh",
        "test_table_migrations.py",
        "tests.support.table_crud",
        "test_refinement_evidence.py",
        "tests.support.index_plans",
    ):
        assert any(required in command for command in commands), required
    runner = Path(ROOT, "tests/formal/tables/check.sh").read_text(encoding="utf-8")
    assert "tests/formal/tables/*.qnt" in runner and "--backend=tlc --invariant=safe" in runner
    uploads = [
        s["with"] for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")
    ]
    assert any("artifacts/formal/tables/*.log" in u["path"] for u in uploads)
    assert any("artifacts/formal/tables/*.md" in u["path"] for u in uploads)
    assert "table-contracts" in jobs["test"]["needs"]
    assert any(
        step.get("env", {}).get("TABLE_RESULT") == "${{ needs.table-contracts.result }}"
        and 'test "$TABLE_RESULT" = success' in step.get("run", "")
        for step in jobs["test"]["steps"]
    )


def test_query_plan_regressions():
    """監査履歴の索引を外すと全件走査と索引の利用漏れを検出し、別の検索の許可では通過しない。"""
    import json
    import sqlite3

    from tests.support.index_plans import (
        ALERT_OBSERVATION_QUERY,
        ALERT_OBSERVATION_SHAPE,
        ALERT_PERIOD_SEARCH,
        ALERT_PLAN_ERROR,
        ALERT_REQUEST_SEARCH,
        plan_errors,
    )

    query = "SELECT id FROM audit_events WHERE request_id = ?"
    name = "ix_audit_events_request_id"
    with sqlite3.connect(":memory:", cached_statements=0) as db:
        db.execute("CREATE TABLE audit_events (id TEXT PRIMARY KEY, request_id TEXT)")
        db.execute(f"CREATE INDEX {name} ON audit_events(request_id)")

        def errors():
            steps = db.execute("EXPLAIN QUERY PLAN " + query, ("one",)).fetchall()
            return list(
                plan_errors(
                    {query: [row[3] for row in steps]},
                    {"audit_events": {"SCAN audit_events": "全件取得"}},
                )
            )

        assert not any(name in error or "未審査" in error for error in errors())
        db.execute(f"DROP INDEX {name}")
        detected = errors()
        assert any("未審査の走査: SCAN audit_events" in error for error in detected)
        assert f"受入操作で使われない索引: {name}" in detected

    reviewed = json.loads((ROOT / "tests/support/reviewed_index_scans.json").read_text(encoding="utf-8"))
    assert set(reviewed[ALERT_OBSERVATION_SHAPE]) == {"SCAN alert_rules"}
    indexed = [
        "SCAN alert_rules",
        "SEARCH assets USING INDEX sqlite_autoindex_assets_1 (id=?)",
        "CORRELATED SCALAR SUBQUERY 1",
        ALERT_REQUEST_SEARCH,
        "CORRELATED SCALAR SUBQUERY 2",
        ALERT_PERIOD_SEARCH,
        "USE TEMP B-TREE FOR ORDER BY",
    ]

    def alert_errors(details, query=ALERT_OBSERVATION_QUERY):
        return list(plan_errors({query: details}, reviewed))

    baseline = alert_errors(indexed)
    assert ALERT_PLAN_ERROR not in baseline
    assert not any("未審査の走査" in error for error in baseline)
    for lookup in (ALERT_REQUEST_SEARCH, ALERT_PERIOD_SEARCH):
        assert ALERT_PLAN_ERROR in alert_errors([step for step in indexed if step != lookup])
    assert ALERT_PLAN_ERROR in alert_errors([*indexed, "SCAN alert_rules"])
    assert ALERT_PLAN_ERROR in alert_errors([*indexed, "USE TEMP B-TREE FOR DISTINCT"])
    assert any(
        "未審査の走査: SCAN invocation_logs" in error
        for error in alert_errors([*indexed, "SCAN invocation_logs"])
    )
    assert any(
        "未審査の走査: SCAN alert_rules" in error
        for error in alert_errors(indexed, ALERT_OBSERVATION_QUERY + " LIMIT ?")
    )
    changed_projection = ALERT_OBSERVATION_QUERY.replace("SELECT ", "SELECT 1, ", 1)
    assert ALERT_PLAN_ERROR in alert_errors(indexed, changed_projection)


def test_database_scale_gate():
    """DDLと測定コードの変更を判定し、大量データ検証を必須ジョブで実行して測定結果を保存する。"""
    jobs = yaml.load((ROOT / ".github/workflows/check.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
    steps = jobs["table-contracts"]["steps"]
    scope = next(step for step in steps if step.get("id") == "scale")
    assert "if" not in scope and "continue-on-error" not in scope
    for path in (
        "packages/database/migrations",
        "packages/database/src",
        "packages/database/alembic.ini",
        "tests/support/database_scale.py",
        "tests/support/database_schema.py",
        "packages/backend/src/app/apis/organization/audit.py",
        "packages/backend/src/app/apis/consumer/access_logs.py",
        "packages/backend/src/app/apis/organization/metrics.py",
    ):
        assert path in scope["run"].replace(")", " ").split()
    run = next(step for step in steps if " -m tests.support.database_scale" in step.get("run", ""))
    assert run["if"] == "steps.scale.outputs.required == 'true'"
    assert "continue-on-error" not in run
    assert "--rows-per-table" not in run["run"]
    assert any(
        step.get("if") == "always()"
        and "artifacts/formal/tables/*.json" in step.get("with", {}).get("path", "")
        for step in steps
    )


def test_database_scale_regressions():
    """対象表の全件走査、検索と無関係な索引、P95の上限超過をそれぞれ検出する。"""
    from tests.support.database_scale import P95_LIMIT_MS, latency_errors, violations

    indexed = {
        "Node Type": "Index Scan",
        "Relation Name": "audit_events",
        "Index Name": "lookup",
        "Index Cond": "(request_id = 'a')",
    }
    args = ("audit_events", "request_id")
    assert not violations(indexed, *args)
    assert not latency_errors(P95_LIMIT_MS, P95_LIMIT_MS)
    assert latency_errors(P95_LIMIT_MS + 1, P95_LIMIT_MS)
    assert violations({**indexed, "Index Cond": "(asset_id = 'a')"}, *args)
    mixed = {
        "Node Type": "Nested Loop",
        "Plans": [indexed, {"Node Type": "Seq Scan", "Relation Name": "audit_events"}],
    }
    assert violations(mixed, *args)
    recent = {
        **indexed,
        "Index Name": "ix_audit_events_at_id",
        "Index Cond": "",
        "Filter": "asset_id = 'asset-0'",
        "Actual Rows": 50,
        "Rows Removed by Filter": 50,
    }
    assert not violations(recent, "audit_events", "asset_id", hot_scan_limit=110)
    assert violations(
        {**recent, "Rows Removed by Filter": 5000}, "audit_events", "asset_id", hot_scan_limit=110
    )
    download = {**indexed, "Actual Rows": 251, "Rows Removed by Filter": 9}
    assert not violations(download, *args, page_scan_limit=300)
    assert violations({**download, "Rows Removed by Filter": 5000}, *args, page_scan_limit=300)


def test_database_scale_default_reaches_both_stages(monkeypatch):
    """CIが行数を指定しないとき、投入と測定に各表1,000万行を渡す。"""
    import sys
    from contextlib import nullcontext
    from unittest.mock import Mock

    from tests.support import database_scale as scale

    monkeypatch.setattr(sys, "argv", ["database_scale"])
    monkeypatch.setenv("TABLE_TEST_POSTGRES_URL", "postgresql+psycopg://postgres@127.0.0.1/postgres")
    # ローカルDBでの大規模実行と分け、起動から二つの処理への引数だけを照合する。
    monkeypatch.setattr(scale, "isolated_url", nullcontext)
    monkeypatch.setattr(scale.command, "upgrade", Mock())
    db = Mock()
    monkeypatch.setattr(scale, "engine", Mock(return_value=db))
    populate, benchmark = Mock(), Mock()
    monkeypatch.setattr(scale, "populate", populate)
    monkeypatch.setattr(scale, "benchmark", benchmark)
    monkeypatch.setenv("DSQL_HOST", "unreachable.invalid")
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "local-test")

    scale.main()

    assert populate.call_args.args == benchmark.call_args.args == (db, 10_000_000), (
        "[database-scale-default-rows]"
    )


def _measure_with_local_timer(monkeypatch, *, broad, samples):
    """ローカルの実SQLを使い、PostgreSQLでしか返らない実行計画と時計だけを固定する。"""
    from itertools import chain, repeat
    from types import SimpleNamespace

    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import Connection

    from tests.support import database_scale as scale

    original = Connection.exec_driver_sql
    plan = {"Node Type": "Seq Scan", "Relation Name": "audit_events"}
    if not broad:
        plan.update(
            {
                "Node Type": "Index Scan",
                "Index Name": "lookup",
                "Index Cond": "(request_id = 'one')",
            }
        )

    def execute(conn, statement, params=None, execution_options=None):
        if statement.startswith("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "):
            return SimpleNamespace(scalar_one=lambda: [{"Plan": plan}])
        return original(conn, statement, params, execution_options)

    # ウォームアップは計測上限を超えていても、標本に含めない。
    seconds = (point for ms in (60_000, *samples) for point in (0.0, ms / 1000))
    clock = chain(seconds, repeat(0.0))
    monkeypatch.setattr(Connection, "exec_driver_sql", execute)
    monkeypatch.setattr(scale, "perf_counter", lambda: next(clock))
    db = create_engine("sqlite://")
    try:
        return scale.measure(
            db,
            lambda session: session.scalar(text("SELECT :request_id"), {"request_id": "one"}),
            str,
            "one",
            table="audit_events",
            condition="request_id",
            broad=broad,
        )
    finally:
        db.dispose()


def test_database_scale_uses_nearest_rank_p95(monkeypatch):
    """局所検索は暖機を除く20回の19番目を250msと比較する。"""
    samples = [100] * 17 + [250, 260, 500]
    row = _measure_with_local_timer(monkeypatch, broad=False, samples=samples)
    assert row["samples_ms"] == samples and row["sql_counts_including_warmup"] == [1] * 21
    assert (row["p95_ms"], row["limit_ms"], row["errors"]) == (
        260,
        250,
        ["応答時間 260.00 ms が上限 250 ms を超過"],
    ), "[database-scale-nearest-rank]"


def test_database_scale_uses_full_history_maximum(monkeypatch):
    """全期間集計は暖機後の3回の最大を20秒と比較し、局所検索用の索引条件を強制しない。"""
    samples = [1000, 21_000, 1000]
    row = _measure_with_local_timer(monkeypatch, broad=True, samples=samples)
    assert row["samples_ms"] == samples and row["sql_counts_including_warmup"] == [1] * 4
    assert (row["max_ms"], row["limit_ms"], row["errors"]) == (
        21_000,
        20_000,
        ["応答時間 21000.00 ms が上限 20000 ms を超過"],
    ), "[database-scale-full-history-max]"
