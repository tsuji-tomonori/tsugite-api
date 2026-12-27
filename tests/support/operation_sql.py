"""隔離DBで実行した要求ごとのSQL、トランザクションと確定した行・列の差分を収集する。"""

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from collections import defaultdict
from contextlib import ExitStack, contextmanager
from hashlib import sha256
from pathlib import Path
from threading import Lock

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from sqlalchemy import create_engine, event
from starlette.routing import compile_path
from tsugite_db.session import engine

from tests.support.obligation_trace import row_changes
from tests.support.table_crud import snapshot

ROOT = str(Path.cwd()) + "/"


def origin():
    """テストの別取引とアプリ側のSQLを、実際の呼び出し位置で分ける。"""
    frame = sys._getframe(1)
    while frame:
        path = frame.f_code.co_filename
        if path.startswith(ROOT + "packages/") or path == ROOT + "tests/support/decision_replay.py":
            return f"{path.removeprefix(ROOT)}:{frame.f_lineno}:{frame.f_code.co_name}"
        frame = frame.f_back
    raise ValueError("SQLの呼出位置が不明です")


def template(statement):
    """SQLの構造とバインドの位置だけを保存し、文字列・数値リテラルやコメントを保存しない。"""
    masked = re.sub(r"'(?:''|[^'])*'|/\*.*?\*/|--[^\n]*|\b\d+(?:\.\d+)?\b", "?", statement, flags=re.S)
    return " ".join(masked.split())


@contextmanager
def statements(database, queries):
    reads = defaultdict(set)
    transactions = {}
    log = []

    def authorize(action, table, column, schema, source):
        if action == sqlite3.SQLITE_READ:
            reads[table].add(column)
        return sqlite3.SQLITE_OK

    def install(connection, record, proxy):
        connection.set_authorizer(authorize)

    def remove(connection, record):
        if connection is not None:
            connection.set_authorizer(None)

    def capture(connection, cursor, statement, parameters, context, many):
        sql = template(statement)
        digest = sha256(sql.encode()).hexdigest()[:20]
        if queries.setdefault(digest, sql) != sql:
            raise ValueError("SQLの識別子が重複しました")
        entry = {
            "id": digest,
            "rowcount": None,
            "outcome": "open",
            "origin": origin(),
            "batch": len(parameters) if many else 1,
        }
        # 実行値を保存せず、並び順と型だけで証明対象のプレースホルダーを追跡する。
        compiled = context.compiled
        if (
            compiled is not None
            and compiled.positiontup
            and not many
            and re.search(
                r" (?:FROM|UPDATE) (?:access_rights|scoped_operation_rules|directory_tree) ",
                " " + sql + " ",
            )
        ):
            entry["bindings"] = [
                [name, str(compiled.binds[name].type)]
                for name in compiled.positiontup
                if re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", name)
            ]
            entry["arity"] = len(parameters)
            entry["literal"] = sql != " ".join(statement.split())
        transactions.setdefault(connection, []).append(entry)
        log.append(entry)

    def executed(connection, cursor, statement, parameters, context, many):
        transactions[connection][-1]["rowcount"] = cursor.rowcount

    def finish(connection, outcome):
        for entry in transactions.pop(connection, []):
            entry["outcome"] = outcome

    hooks = {
        "checkout": install,
        "checkin": remove,
        "before_cursor_execute": capture,
        "after_cursor_execute": executed,
        "commit": lambda connection: finish(connection, "commit"),
        "rollback": lambda connection: finish(connection, "rollback"),
    }
    with ExitStack() as stack:
        for name, listener in hooks.items():
            event.listen(database, name, listener)
            stack.callback(event.remove, database, name, listener)
        yield reads, log


def changed_rows(before, after, sql, queries):
    """主キーは同じ観測内で一意な通し番号に置き換える。"""
    result, competing = [], []
    writers = [
        s
        for s in sql
        if s["outcome"] == "commit" and queries[s["id"]].startswith("UPDATE access_rights ")
    ]
    for table, key, old, new, columns in row_changes(before, after):
        verb = "C" if not old else "D" if not new else "U"
        ordinal = sorted(before[table].keys() | after[table].keys()).index(key) + 1
        entry = {"table": table, "verb": verb, "row": ordinal, "columns": columns}
        if (
            table == "access_rights"
            and len(writers) == 1
            and writers[0]["origin"].endswith(":revoke_during_read")
            and old.get("status") == "approved"
            and new.get("status") == "revoked"
            and columns == ["revision", "status"]
        ):
            competing.append(entry)
        else:
            result.append(entry)
    return result, competing


class Capture:
    def __init__(self):
        self.records = []
        self.queries = {}
        self.samples = {}

    def pytest_runtest_logreport(self, report):
        if report.when == "call" and report.passed:
            for name, value in report.user_properties:
                if name == "sample_operations":
                    if self.samples:
                        raise ValueError("商品API実行が重複しています")
                    self.samples = json.loads(value)

    @pytest.fixture(autouse=True)
    def observe(self, request, monkeypatch):
        if "portal" not in request.fixturenames:
            return
        from api_auth import authorizer
        from app import migrate

        from packages.tools.operations import sync_member_emails
        from tests.support.operation_results import projection
        from tests.support.operation_rows import INITIAL_ADMINISTRATORS, verify

        portal = request.getfixturevalue("portal")
        # 計測用の読取をアプリのSELECT回数や列の検査に混ぜない。
        if engine().dialect.name != "sqlite" or not engine().url.database:
            raise ValueError("実行観測は隔離したファイルSQLiteだけで行います")
        observer = create_engine(engine().url)
        request.addfinalizer(observer.dispose)
        routes = [
            (r, compile_path(r.path)[0])
            for r in iter_route_contexts(portal.app.routes)
            if isinstance(r.original_route, APIRoute)
        ]

        @contextmanager
        def measure(route, http=None, params=None):
            record = {"test": request.node.nodeid, "route": route, "status": 0}
            previous = snapshot(observer)
            try:
                with statements(engine(), self.queries) as (reads, sql):
                    yield record
            finally:
                # 入力不正を返した要求を観測器で再解釈しない。
                if (
                    route == "POST /api/requests/{key}/{project}/{environment}"
                    and record["status"] == 200
                ):
                    record["revocation"] = json.loads(http.content)["action"] == "revoke"
                current = snapshot(observer)
                changes, competing = changed_rows(previous, current, sql, self.queries)
                record.update(
                    read={t: sorted(c) for t, c in reads.items()},
                    sql=sql,
                    changes=changes,
                    competing=competing,
                )
                self.records.append(record)
                verify(
                    record,
                    previous,
                    current,
                    http,
                    params or {},
                    request.node.stash.get(INITIAL_ADMINISTRATORS, {"admin"}),
                )

        document = request.getfixturevalue("contract_cache")["portal"].document
        send = portal.send
        lock = Lock()
        active = 0
        batch = {}
        stack = ExitStack()

        def observed_send(http, path, params, kwargs):
            # 同じ操作を複数スレッドから送る試験では、区間全体の差分を一度だけ取る。
            # 要求そのものにロックを掛けず、共有エンジンのイベント登録と解除だけを排他する。
            nonlocal active, batch
            with lock:
                if active == 0:
                    batch = stack.enter_context(measure(path, http, params))
                    batch["statuses"] = []
                elif path != batch["route"]:
                    raise ValueError(f"同時実行した別経路の確定行を分離できません {path}")
                active += 1
            status = 0
            try:
                response = send(http, **kwargs)
                status = response.status_code
                observation = projection(document, path, response)
                if observation is not None:
                    with lock:
                        batch.setdefault("responses", []).append(observation)
                return response
            finally:
                with lock:
                    batch["statuses"].append(status)
                    active -= 1
                    if active == 0:
                        batch["status"] = max(batch["statuses"])
                        stack.close()

        def measure_http(http, **kwargs):
            for route, pattern in routes:
                if http.method in route.methods and (match := pattern.fullmatch(http.url.path)):
                    return observed_send(http, f"{http.method} {route.path}", match.groupdict(), kwargs)
            return send(http, **kwargs)

        monkeypatch.setattr(portal, "send", measure_http)
        authorize = authorizer.authorize_event

        def measure_gateway(event, fields):
            with measure("api_auth.authorizer.authorize_event") as record:
                result = authorize(event, fields)
                record["status"] = 200 if result["isAuthorized"] else 403
                return result

        monkeypatch.setattr(authorizer, "authorize_event", measure_gateway)
        sync = sync_member_emails.sync

        def measure_profile(*args, **kwargs):
            with measure("sync_member_emails.sync") as record:
                result = sync(*args, **kwargs)
                record["status"] = 200
                return result

        monkeypatch.setattr(sync_member_emails, "sync", measure_profile)
        install = migrate.install_catalog_sample

        def measure_install(db, *args, **kwargs):
            # 初期登録は呼出元のトランザクションで確定する。flushやcommitを観測側から行わない。
            with ExitStack() as stack:
                record = stack.enter_context(measure("app.migrate.install_catalog_sample"))
                result = install(db, *args, **kwargs)
                pending = stack.pop_all()

            def done(session, transaction):
                if transaction.parent is None:
                    pending.close()

            def committed(session):
                record["status"] = 200

            event.listen(db, "after_commit", committed)
            event.listen(db, "after_transaction_end", done)
            request.addfinalizer(pending.close)
            return result

        monkeypatch.setattr(migrate, "install_catalog_sample", measure_install)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args, tests = parser.parse_known_args()
    start = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    capture = Capture()
    code = pytest.main(
        [
            "-q",
            "--tb=short",
            "--show-capture=no",
            "packages/backend/tests",
            "tests/architecture/database/test_operation_contract.py::test_queries_keep_sample_result_sets",
            *tests,
        ],
        plugins=[capture],
    )
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != start:
        raise ValueError("観測中に実装SHAが変わりました")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "commit": start,
        "queries": capture.queries,
        "samples": capture.samples,
        "records": capture.records,
        "passed": code == 0,
    }
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    raise SystemExit(code)


if __name__ == "__main__":
    main()
