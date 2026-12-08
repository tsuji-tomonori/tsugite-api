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
from app.apis.consumer.access_logs import access_logs, download, log_condition
from app.apis.organization.audit import audit
from app.apis.organization.metrics import metrics
from app.core.auth import Actor
from app.core.log_queries import interval
from fastapi import Response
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


def latency_errors(measured, limit):
    if measured > limit:
        return [f"応答時間 {measured:.2f} ms が上限 {limit} ms を超過"]
    return []


def violations(plan, table, condition, *, hot_scan_limit=0, page_scan_limit=0):
    nodes = list(plan_nodes(plan))
    indexes = [n for n in nodes if "Index Name" in n]
    errors = []
    if any(n.get("Relation Name") == table and n["Node Type"] == "Seq Scan" for n in nodes):
        errors.append(f"{table} を全件走査")
    # 半数が該当する人気商品では、読み飛ばしを含む期待行数に比例した時刻索引走査も許容する。
    bounded = hot_scan_limit and any(
        n.get("Index Name") == "ix_audit_events_at_id"
        and n.get("Actual Rows", 0) + n.get("Rows Removed by Filter", 0) <= hot_scan_limit
        and "asset_id" in n.get("Filter", "")
        for n in indexes
    )
    if not bounded and not any(condition in n.get("Index Cond", "") for n in indexes):
        errors.append(f"索引で検索条件 {condition} を絞り込めない")
    if page_scan_limit and any(
        n.get("Relation Name") == table
        and (n["Actual Rows"] + n.get("Rows Removed by Filter", 0)) * n.get("Actual Loops", 1)
        > page_scan_limit
        for n in nodes
    ):
        errors.append(f"ページ取得で {page_scan_limit} 行を超えて走査")
    return errors


def measure(
    db,
    query,
    observe,
    expected,
    *,
    table,
    condition="",
    sql_budget=1,
    broad=False,
    hot_scan_limit=0,
    page_scan_limit=0,
):
    sql_counts, times, queries, errors = [], [], {}, []
    count = 0

    def capture(conn, cursor, stmt, params, context, many):
        nonlocal count
        count += 1
        queries.setdefault(stmt, params)

    with db.connect() as conn:
        event.listen(conn, "before_cursor_execute", capture)
        try:
            # 全期間集計はウォームアップ後に3回だけ測り、最大値で判定する。
            for index in range(1 + (3 if broad else SAMPLES)):
                count = 0
                with Session(conn) as session:
                    start = perf_counter()
                    result = query(session)
                    elapsed = (perf_counter() - start) * 1000
                    actual = observe(result)
                sql_counts.append(count)
                if actual != expected:
                    errors.append(f"結果不一致: {actual!r} != {expected!r}")
                    break
                if count != sql_budget:
                    errors.append(f"SQL {count} 文（期待値 {sql_budget} 文）")
                    break
                if index:
                    times.append(elapsed)
                del result
        finally:
            event.remove(conn, "before_cursor_execute", capture)
        plans = []
        for stmt, params in queries.items():
            plan = conn.exec_driver_sql(
                "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + stmt, params
            ).scalar_one()[0]
            plans.append({"sql": stmt, "plan": plan})
            if not broad:
                errors.extend(
                    violations(
                        plan["Plan"],
                        table,
                        condition,
                        hot_scan_limit=hot_scan_limit,
                        page_scan_limit=page_scan_limit,
                    )
                )
    statistic = "max_ms" if broad else "p95_ms"
    limit = 20_000 if broad else P95_LIMIT_MS
    measured = sorted(times)[math.ceil(len(times) * (1 if broad else 0.95)) - 1] if times else None
    if measured is not None:
        errors.extend(latency_errors(measured, limit))
    return {
        "sql_counts_including_warmup": sql_counts,
        "sql_budget": sql_budget,
        "expected": expected,
        "plans": plans,
        "samples_ms": times,
        statistic: measured,
        "limit_ms": limit,
        "errors": errors,
    }


def benchmark(db, rows):
    actor = Actor("user-1", frozenset(), frozenset(), auditor=True, machine=False)
    end = START + timedelta(seconds=rows // 10 + 1)
    period = interval(max(START, end - timedelta(days=31)), end, status=0)
    report = {
        "postgres_version": db.dialect.server_version_info,
        "rows_per_table": rows,
        "cases": {},
    }

    def record(name, *args, **kwargs):
        result = measure(db, *args, **kwargs)
        report["cases"][name] = result
        print(f"{name}: {result.get('p95_ms', result.get('max_ms'))} ms {result['errors']}", flush=True)
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")

    def key(n):
        return f"{n:016}"

    def audit_ids(results):
        return [row.id for row in results]

    audit_table = "audit_events"
    log_table = "invocation_logs"
    record(
        "監査リクエスト照合",
        lambda s: audit(actor, s, Response(), request_id=key(rows // 2), limit=50, offset=0),
        audit_ids,
        [key(rows // 2)],
        table=audit_table,
        condition="request_id",
    )
    record(
        "商品別監査履歴",
        lambda s: audit(actor, s, Response(), asset_id="asset-1", limit=50, offset=0),
        len,
        50,
        table=audit_table,
        condition="asset_id",
    )
    for skip in (0, min(100_000, rows // 4)):
        newest = rows - rows % 2 - 2 * skip
        record(
            f"人気商品の監査履歴 offset={skip}",
            lambda s, offset=skip: audit(
                actor, s, Response(), asset_id="asset-0", limit=50, offset=offset
            ),
            audit_ids,
            [key(newest - n * 2) for n in range(50)],
            table=audit_table,
            condition="asset_id",
            hot_scan_limit=2 * (skip + 50) + 10,
        )
    record(
        "本人の呼び出し履歴",
        lambda s: access_logs(log_condition(actor, s), s, Response(), period, limit=50, offset=0),
        len,
        50,
        table=log_table,
        condition="actor",
    )

    def calls(result):
        return sum(point["calls"] for point in result["points"])

    window_seconds = min(3600, rows // 1000)
    hour = interval(START, START + timedelta(seconds=window_seconds), status=0)
    record(
        f"期間集計 {window_seconds}秒",
        lambda s: metrics(actor, s, hour),
        calls,
        window_seconds * 10 - 1,
        table=log_table,
        condition="at",
    )
    record(
        "全期間の集計",
        lambda s: metrics(actor, s, period, minutes="1440"),
        calls,
        rows - max(0, int((period[0] - START).total_seconds()) * 10 - 1),
        table=log_table,
        broad=True,
    )

    def chunk(session, cursor=""):
        return download(log_condition(actor, session, "audit"), session, period, cursor=cursor)

    def downloaded(response):
        ids = [json.loads(line)["request_id"] for line in bytes(response.body).splitlines()]
        token = response.headers.get("x-next-cursor")
        if token:
            stamp, key = token.split("|", 1)
            token = datetime.fromisoformat(stamp).astimezone(UTC).isoformat() + "|" + key
        return ids, token

    def cursor(n):
        return (START + timedelta(seconds=n // 10)).isoformat() + "|" + key(n)

    # 期間内の中間から同一秒内の次の行に移り、末尾の端数でもカーソルが消えることを確認する。
    first = max(1, int((period[0] - START).total_seconds()) * 10)
    middle = (first + rows) // 2 + 3
    for label, after, initial in (
        ("先頭", first - 1, ""),
        ("深部", middle, cursor(middle)),
        ("末尾", rows - 7, cursor(rows - 7)),
    ):
        stop = min(rows, after + 250)
        record(
            f"ダウンロード・{label}",
            lambda s, token=initial: chunk(s, token),
            downloaded,
            ([key(n) for n in range(after + 1, stop + 1)], cursor(stop) if stop < rows else None),
            table=log_table,
            condition="at",
            page_scan_limit=300,
        )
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
            start = perf_counter()
            populate(engine(), args.rows_per_table)
            print(f"データ投入・統計更新: {perf_counter() - start:.1f} 秒", flush=True)
            start = perf_counter()
            benchmark(engine(), args.rows_per_table)
            print(f"性能検査: {perf_counter() - start:.1f} 秒", flush=True)
        finally:
            engine().dispose()
            engine.cache_clear()


if __name__ == "__main__":
    main()
