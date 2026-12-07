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
    import sqlite3

    from tests.support.index_plans import plan_errors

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
