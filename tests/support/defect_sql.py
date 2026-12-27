"""テスト本体でDBが実行した文の構造と取引の終了だけを変異判定に渡す。"""

import json
from collections import Counter
from contextlib import ExitStack

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from tests.support.operation_sql import template


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    statements = Counter()
    pending = {}

    def executed(connection, cursor, statement, parameters, context, many):
        sql = template(statement)
        if sql.startswith(("SELECT ", "INSERT ", "UPDATE ", "DELETE ", "ALTER ", "CREATE ", "DROP ")):
            statements[sql] += 1
            if sql.startswith(("INSERT ", "UPDATE ", "DELETE ")):
                pending.setdefault(connection, []).append(" ".join(sql.split()[:3]))

    def finish(connection, result):
        changes = pending.pop(connection, [])
        if changes:
            statements[result + " " + " | ".join(changes)] += 1

    with ExitStack() as stack:
        for name, listener in (
            ("after_cursor_execute", executed),
            ("commit", lambda connection: finish(connection, "COMMIT")),
            ("rollback", lambda connection: finish(connection, "ROLLBACK")),
        ):
            event.listen(Engine, name, listener)
            stack.callback(event.remove, Engine, name, listener)
        try:
            return (yield)
        finally:
            item.user_properties.append(("statements", json.dumps(statements, sort_keys=True)))
