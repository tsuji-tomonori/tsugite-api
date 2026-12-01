"""受入操作が実際に発行したSELECTの実行計画を収集し、索引の利用を検査する。"""

import json
import re
from pathlib import Path

import pytest
from sqlalchemy import UniqueConstraint, event
from tsugite_db.models import Base
from tsugite_db.session import engine


class QueryPlans:
    def __init__(self):
        self.plans = {}

    @pytest.fixture(autouse=True)
    def capture(self, portal):
        database = engine()

        def explain(connection, cursor, statement, parameters, context, many):
            if not statement.lstrip().upper().startswith("SELECT "):
                return
            if statement in self.plans:
                return
            plan = connection.connection.driver_connection.execute(
                "EXPLAIN QUERY PLAN " + statement, parameters
            ).fetchall()
            self.plans[statement] = [row[3] for row in plan]

        event.listen(database, "before_cursor_execute", explain)
        try:
            yield
        finally:
            event.remove(database, "before_cursor_execute", explain)


def plan_errors(plans, reviewed):
    tables = Base.metadata.tables
    used = set()
    for sql, details in plans.items():
        shape = re.sub(r"\?(?:, \?)+", "?", " ".join(sql.split()).partition(" FROM ")[2])
        for detail in details:
            index = re.search(r" USING (?:COVERING )?INDEX (\w+)", detail)
            if index:
                used.add(index[1])
            scan = re.match(r"SCAN (\w+)", detail)
            if (
                scan
                and re.sub(r"_\d+$", "", scan[1]) in tables
                and not reviewed.get(shape, {}).get(detail)
            ):
                yield f"未審査の走査: {detail} — {shape}"
    for table in tables.values():
        keys = [tuple(table.primary_key.columns.keys())]
        keys.extend(
            tuple(key.columns.keys()) for key in table.constraints if isinstance(key, UniqueConstraint)
        )
        indexes = [(idx.name, tuple(idx.columns.keys())) for idx in table.indexes]
        for name, columns in indexes:
            if name not in used:
                yield f"受入操作で使われない索引: {name}"
            others = keys + [cols for other, cols in indexes if other != name]
            if any(columns == other[: len(columns)] for other in others):
                yield f"左端列が既存キーと重複する索引: {name}"


def main():
    observation = QueryPlans()
    result = pytest.main(
        [
            "-q",
            "packages/backend/tests/test_governance.py",
            "packages/backend/tests/test_quint_interest.py",
            "packages/backend/tests/test_required_audit_scope.py",
            "packages/backend/tests/test_required_products.py::test_project_transfer_with_established_usage",
        ],
        plugins=[observation],
    )
    if result:
        raise SystemExit(result)
    path = Path("artifacts/formal/tables/index-plans.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(observation.plans, indent=2, sort_keys=True) + "\n")
    reviewed = json.loads(Path(__file__).with_name("reviewed_index_scans.json").read_text())
    errors = list(plan_errors(observation.plans, reviewed))
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
