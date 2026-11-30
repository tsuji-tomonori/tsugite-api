"""ローカルPostgreSQLに大量の履歴を作成し、APIの検索計画と応答時間を検証する。"""

import argparse
import json
import math
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from app.apis.catalog.audit import audit
from app.apis.governance.observability import access_logs, interval, log_condition
from app.core.auth import Actor
from sqlalchemy import event, make_url, text
from sqlalchemy.orm import Session
from tsugite_db.session import engine

from tests.support.database_schema import isolated_url

START = datetime(2026, 1, 1, tzinfo=UTC)
SAMPLES = 20
P95_LIMIT_MS = 250
REPORT = Path("artifacts/formal/tables/database-scale.json")

SEEDS = {
    "audit_events": """
        INSERT INTO audit_events (id, at, actor, project, owner, asset_id, environment,
                                  action, detail, request_id)
        SELECT key, stamp, actor, 'project', 'owner', asset, 'prod', 'invoke.ok', 'OK', key
        FROM samples""",
    "invocation_logs": """
        INSERT INTO invocation_logs (request_id, at, actor, project, owner, asset_id,
                                     environment, method, operation, status, duration_ms)
        SELECT key, stamp, actor, 'project', 'owner', asset, 'prod', 'GET', '/items', 200, 10
        FROM samples""",
}
SERIES = """
    WITH samples AS (
        SELECT lpad(n::text, 16, '0') AS key,
               timestamptz '2026-01-01 00:00:00+00' + (n / 10) * interval '1 second' AS stamp,
               'user-' || (n % 1000) AS actor,
               'asset-' || (CASE WHEN n % 2 = 0 THEN 0 ELSE n % 100 END) AS asset
        FROM generate_series(:first, :last) AS n)
"""


def populate(db, rows):
    for table, insert in SEEDS.items():
        for first in range(1, rows + 1, 100_000):
            with db.begin() as conn:
                conn.execute(text(SERIES + insert), {"first": first, "last": min(rows, first + 99_999)})
        with db.begin() as conn:
            conn.exec_driver_sql(f"ANALYZE {table}")
            count = conn.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one()
        if count != rows:
            raise ValueError(f"{table}: {count} 件（期待値 {rows} 件）")
        print(f"{table}: {count:,} 件", flush=True)


def plan_nodes(node) -> Iterator[dict]:
    yield node
    for child in node.get("Plans", []):
        yield from plan_nodes(child)


def violations(plan, table, condition, p95):
    nodes = list(plan_nodes(plan))
    indexes = [n for n in nodes if "Index Name" in n]
    errors = []
    if any(n.get("Relation Name") == table and n["Node Type"] == "Seq Scan" for n in nodes):
        errors.append(f"{table} を全件走査")
    if not any(condition in n.get("Index Cond", "") for n in indexes):
        errors.append(f"索引で検索条件 {condition} を絞り込めない")
    if p95 > P95_LIMIT_MS:
        errors.append(f"P95 {p95:.2f} ms が上限 {P95_LIMIT_MS} ms を超過")
    return errors


def measure(db, query, table, condition, expected):
    statements = []

    def capture(conn, cursor, stmt, params, context, many):
        statements.append((stmt, params))

    with db.connect() as conn, Session(conn) as session:
        event.listen(conn, "before_cursor_execute", capture)
        warm = query(session)
        event.remove(conn, "before_cursor_execute", capture)
        if len(warm) != expected or len(statements) != 1:
            raise ValueError(f"検索結果 {len(warm)} 件、SQL {len(statements)} 文")
        del warm
        stmt, params = statements[0]
        plan = conn.exec_driver_sql(
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + stmt, params
        ).scalar_one()[0]
        times = []
        for _ in range(SAMPLES):
            start = perf_counter()
            result = query(session)
            times.append((perf_counter() - start) * 1000)
            if len(result) != expected:
                raise ValueError(f"検索結果 {len(result)} 件（期待値 {expected} 件）")
            del result
    p95 = sorted(times)[math.ceil(len(times) * 0.95) - 1]
    return {
        "rows_returned": expected,
        "sql": stmt,
        "plan": plan,
        "samples_ms": times,
        "p95_ms": p95,
        "errors": violations(plan["Plan"], table, condition, p95),
    }


def benchmark(db, rows):
    populate(db, rows)
    actor = Actor("user-1", frozenset(), frozenset(), auditor=True, machine=False)
    end = START + timedelta(seconds=rows // 10 + 1)
    period = interval(max(START, end - timedelta(days=31)), end, status=0)
    report = {
        "postgres_version": db.dialect.server_version_info,
        "rows_per_table": rows,
        "p95_limit_ms": P95_LIMIT_MS,
        "cases": {},
    }
    cases = (
        (
            "監査リクエスト照合",
            "audit_events",
            "request_id",
            1,
            lambda s: audit(actor, s, request_id=f"{rows // 2:016}", limit=50, offset=0),
        ),
        (
            "商品別監査履歴",
            "audit_events",
            "asset_id",
            50,
            lambda s: audit(actor, s, asset_id="asset-1", limit=50, offset=0),
        ),
        (
            "本人の呼び出し履歴",
            "invocation_logs",
            "actor",
            50,
            lambda s: access_logs(log_condition(actor, s), s, period, limit=50, offset=0),
        ),
    )
    for name, table, condition, expected, query in cases:
        result = measure(db, query, table, condition, expected)
        report["cases"][name] = result
        print(f"{name}: P95 {result['p95_ms']:.2f} ms {result['errors']}", flush=True)
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if any(case["errors"] for case in report["cases"].values()):
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rows-per-table", type=int, default=10_000_000, help="各履歴表の行数（5万以上）"
    )
    args = parser.parse_args()
    url = os.environ.get("TABLE_TEST_POSTGRES_URL", "postgresql+psycopg://postgres@127.0.0.1/postgres")
    target = make_url(url)
    if (
        target.drivername != "postgresql+psycopg"
        or target.host not in {"localhost", "127.0.0.1", "::1"}
        or target.query
    ):
        parser.error("TABLE_TEST_POSTGRES_URL にはローカルのPostgreSQLを指定してください")
    if args.rows_per_table < 50_000:
        parser.error("各表5万件以上を指定してください")
    with isolated_url(url) as test_url, patch.dict(os.environ, DATABASE_URL=test_url):
        os.environ.pop("DSQL_HOST", None)
        os.environ.pop("AWS_LAMBDA_FUNCTION_NAME", None)
        engine.cache_clear()
        try:
            command.upgrade(Config("packages/database/alembic.ini"), "head")
            benchmark(engine(), args.rows_per_table)
        finally:
            engine().dispose()
            engine.cache_clear()


if __name__ == "__main__":
    main()
