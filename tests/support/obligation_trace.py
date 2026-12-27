"""重点条件の実装再生で発行SQL、確定行、実行した検査式と変異の検出位置を収集する。"""

import ast
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import event, inspect
from starlette.routing import compile_path
from tsugite_db.models import Base
from tsugite_db.session import engine

from packages.tools.design.effects import SourceIndex
from packages.tools.design.formal_case_model import CASES
from packages.tools.design.formal_changes import git
from packages.tools.design.generate import catalog, dependencies, symbol
from packages.tools.design.obligation_trace import (
    ADMIN,
    HANDOFF,
    ROOT,
    Evidence,
    Statement,
    bindings,
    report,
)
from packages.tools.testing.mutation_test import copy_sources, run_test
from tests.formal.tables.changes import DB, MODELS, SPECS, changed_tables, referenced_tables, sources
from tests.support.item_observations import STEP_OBSERVER
from tests.support.quint import HTTP_STATUS
from tests.support.table_crud import snapshot


def inventory(plans):
    index = SourceIndex()
    reached = set()
    operations = {}
    writes = set()
    for demo in (True, False):
        for (path, method), (route, _) in catalog(demo)[1].items():
            facts = index.trace(symbol(f) for f in dependencies(route.dependant))
            reached.update(facts.calls)
            writes.update(
                (table, func)
                for kind, table, action, func, *_ in facts.effects
                if kind == "SQL" and action in {"C", "U", "D"}
            )
            for claim, mutation in plans.values():
                if index.paths[symbol(route.endpoint)] == ROOT / mutation.source and method == (
                    "PUT" if claim == ADMIN else "GET"
                ):
                    if demo and claim in operations:
                        raise ValueError(f"{claim.identifier}: 対象APIが重複しています")
                    operations[claim] = (method, route.path, symbol(route.endpoint), facts.calls)
    for func in index.functions.keys() - reached:
        for kind, table, action, *_ in index.inspect(func).effects:
            for claim, _ in plans.values():
                if kind == "SQL" and action in {"C", "U", "D"} and table == claim.table:
                    raise ValueError(f"{claim.identifier}: 未登録の更新経路 {func}")
    return index, operations, writes


def schema(table, files):
    catalog_db = inspect(engine())
    model = Base.metadata.tables[table]
    columns = {c["name"] for c in catalog_db.get_columns(table)}
    pk = catalog_db.get_pk_constraint(table)["constrained_columns"]
    indexes = {i["name"]: i["column_names"] for i in catalog_db.get_indexes(table)}
    assert columns == set(model.columns.keys()) and pk == list(model.primary_key.columns.keys()), table
    assert indexes == {i.name: list(i.columns.keys()) for i in model.indexes}, table
    revisions = ScriptDirectory.from_config(Config(str(ROOT / DB / "alembic.ini")))
    history = []
    for rev in revisions.walk_revisions():
        path = Path(rev.path)
        if table in referenced_tables(ast.parse(path.read_text()), {table}):
            history.append(rev.revision)
            files.add(str(path.relative_to(ROOT)))
    assert history, table
    files.update({f"{MODELS}{table}.py", f"{SPECS}{table}.qnt"})
    return f"`{table}`　列 {', '.join(sorted(columns))}　主キー {pk}　索引 {indexes}　移行版 {', '.join(reversed(history))}"


def row_changes(previous, current):
    for table, before in previous.items():
        after = current[table]
        for key in sorted(before.keys() | after.keys()):
            old, new = before.get(key, {}), after.get(key, {})
            if old != new:
                columns = sorted(c for c in old.keys() | new.keys() if old.get(c) != new.get(c))
                yield table, key, old, new, columns


def verify_rows(claim, rows, number, path):
    states = CASES[claim.case]
    if claim == ADMIN:
        previous, state = states[number - 1 : number + 1]
        if all(previous[who] == state[who] for who in ("first", "second")):
            assert not rows, (claim.identifier, number)
            return
        assert sorted(r[0] for r in rows) == ["audit_events", "directory_tree"]
        (_, _, audit, entry, _), (_, key, old, new, _) = sorted(rows)
        assert not audit and entry["action"] == ("admin.grant" if state["grant"] else "admin.revoke")
        assert key == ("admin_roles",) and new["revision"] == old.get("revision", 0) + 1
        assert len(json.loads(new["units"])) == sum(state[who] for who in ("first", "second"))
    else:
        (grant,) = [r for r in rows if r[0] == claim.table]
        _, key, old, new, columns = grant
        _, _, _, asset, environment, project, *_ = path.split("/")
        assert key == (f"{asset}/{project}/{environment}",)
        assert columns == ["revision", "status"] and new["revision"] == old["revision"] + 1
        assert (old["status"], new["status"]) == ("approved", "revoked")
        logs = [r for r in rows if r != grant]
        assert all(
            not r[2] and r[0] in {"audit_events", "invocation_logs", "invocation_units"} for r in logs
        )
        (audit,) = [r[3] for r in logs if r[0] == "audit_events"]
        (call,) = [r[3] for r in logs if r[0] == "invocation_logs"]
        assert audit["action"] == "invoke.denied" and call["status"] == 403
        assert [r[3]["unit_id"] for r in logs if r[0] == "invocation_units"] == [project]
        assert all(r[3]["request_id"] == call["request_id"] for r in logs)


class Replay:
    def __init__(self, plans):
        self.plans = plans
        self.index, self.operations, self.writes = inventory(plans)
        self.results = {}
        self.passed = []

    def pytest_runtest_logreport(self, report):
        if report.when == "call" and report.passed and not hasattr(report, "wasxfail"):
            self.passed.append(report.nodeid)

    @pytest.fixture(autouse=True)
    def trace(self, request, portal, monkeypatch):
        node = request.node.nodeid
        claim, mutation = self.plans[node]
        method, path, endpoint, calls = self.operations[claim]
        route = compile_path(path)[0]
        files = {str(self.index.paths[f].relative_to(ROOT)) for f in calls}
        files.update(
            {
                node.partition("::")[0],
                mutation.source,
                f"tests/formal/{claim.case.split('.')[0]}.qnt",
                "packages/tools/design/requirement_model.py",
                "packages/tools/design/formal_case_model.py",
                "packages/tools/design/obligation_trace.py",
                "tests/support/obligation_trace.py",
                "tests/support/item_observations.py",
                "tests/formal/check.sh",
                "packages/tools/testing/mutations/backend_routes.py",
            }
        )
        lines = [f"`{method} {path}` → `{endpoint}`", schema(claim.table, files)]
        for table, func in sorted(self.writes):
            if table == claim.table:
                file = str(self.index.paths[func].relative_to(ROOT))
                files.add(file)
                lines.append(
                    f"静的に抽出した関連更新　`{func}`　`{file}:{self.index.functions[func].lineno}`"
                )
        steps = []
        send = portal.send

        def observe(http, **kwargs):
            if http.method != method or not route.fullmatch(http.url.path):
                return send(http, **kwargs)
            before = snapshot()
            sql = []

            def record(connection, cursor, statement, parameters, context, many):
                frame = sys._getframe(1)
                while frame and not frame.f_code.co_filename.startswith(str(ROOT / "packages/backend")):
                    frame = frame.f_back
                if frame:
                    code = frame.f_code
                    origin = (
                        f"{Path(code.co_filename).relative_to(ROOT)}:{frame.f_lineno} {code.co_qualname}"
                    )
                    sql.append((origin, " ".join(statement.split())))

            db = engine()
            event.listen(db, "after_cursor_execute", record)
            try:
                response = send(http, **kwargs)
            finally:
                event.remove(db, "after_cursor_execute", record)
            rows = list(row_changes(before, snapshot()))
            steps.append({})
            number = len(steps) if claim == ADMIN else len(CASES[claim.case]) - 1
            status = HTTP_STATUS[CASES[claim.case][number]["outcome"]]
            assert response.status_code == status and any(claim.table in s for _, s in sql), (
                claim.identifier
            )
            lines.append(
                f"操作{number}　HTTP 期待 {status} / 実測 {response.status_code}　変更 {len(rows)} 行"
            )
            if claim == HANDOFF:
                writers = [origin for origin, s in sql if s.startswith("UPDATE access_rights ")]
                assert len(writers) == 1 and "revoke_during_read" in writers[0], claim.identifier
            for origin, statement in sql:
                lines.append(Statement(origin, statement))
            for table, key, old, new, columns in rows:
                detail = ", ".join(columns)
                if table == claim.table:
                    detail = ", ".join(f"{c}: {old.get(c)} → {new.get(c)}" for c in columns)
                lines.append(f"  - `{table}{key}`　{detail}")
            verify_rows(claim, rows, number, http.url.path)
            return response

        monkeypatch.setattr(portal, "send", observe)

        def executed(frame, expr):
            if steps and frame.f_code is request.function.__code__:
                steps[-1][expr] = frame.f_lineno
                lines.append(f"  - 検査 `{request.path.name}:{frame.f_lineno}`　`{expr}`")
                if claim == HANDOFF and expr == claim.assertions[1]:
                    local = frame.f_locals
                    assert local["upstream"].call_count == local["before"], claim.identifier
                    lines.append(
                        f"  - 上流呼出し　期待 0 / 実測 {local['upstream'].call_count - local['before']}"
                    )

        request.node.stash[STEP_OBSERVER] = executed
        yield
        self.results[node] = steps, files, lines


def counterexample(workspace, node, claim, mutation, steps):
    path = workspace / mutation.source
    source = path.read_text()
    assert source.count(mutation.before) == 1, claim.identifier
    path.write_text(source.replace(mutation.before, mutation.after))
    try:
        result, cases = run_test(workspace, node)
    finally:
        path.write_text(source)
    filename = node.partition("::")[0]
    locations = {step[claim.assertions[0]] for step in steps if claim.assertions[0] in step}
    if len(locations) != 1:
        raise ValueError(
            f"{claim.identifier}: 変異を検出する検査式が一意ではありません {claim.assertions[0]}"
        )
    (line,) = locations
    expected = 409 if claim == ADMIN else 403
    (case,) = cases
    failure = case.findtext("failure", "")
    assert result.returncode == 1 and case.find("error") is None and case.find("skipped") is None, (
        claim.identifier
    )
    assert [p.get("value") for p in case.findall("properties/property[@name='nodeid']")] == [node], (
        claim.identifier
    )
    assert f"{filename}:{line}: AssertionError" in failure and f"assert 200 == {expected}" in failure, (
        claim.identifier
    )
    return f"変異 `{mutation.layer}`　`{filename}:{line}` で HTTP 期待 {expected} / 実測 200 を検出"


def main():
    commit = git("rev-parse", "HEAD").strip()
    changed = set()
    ddl = set()
    if os.getenv("GITHUB_EVENT_NAME") == "pull_request":
        pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]
        if pr["head"]["sha"] != commit:
            raise ValueError("PR先端と検証対象SHAが異なります")
        base = git("merge-base", pr["base"]["sha"], commit).strip()
        changed = set(git("diff", "--name-only", "--no-renames", base, commit).splitlines())
        if any(path.startswith(DB) for path in changed):
            ddl = changed_tables(sources(base, DB, ".py"), sources(commit, DB, ".py"))
    plans = bindings()
    replay = Replay(plans)
    if pytest.main(["-q", "--tb=short", *plans], plugins=[replay]) != 0:
        raise SystemExit("重点条件の再生に失敗しました")
    if sorted(replay.passed) != sorted(plans):
        raise ValueError(f"重点条件の未実行・重複: {replay.passed}")
    evidence = []
    claims = {}
    with TemporaryDirectory() as directory:
        workspace = Path(directory)
        copy_sources(workspace)
        for node, (steps, files, lines) in replay.results.items():
            claim, mutation = plans[node]
            detection = counterexample(workspace, node, claim, mutation, steps)
            lines.append(detection)
            claims[claim.identifier] = {
                "test": node,
                "mutation": mutation.name,
                "detection": detection,
                "assertions": steps,
                "sql": [vars(line) for line in lines if isinstance(line, Statement)],
                "observed": [line for line in lines if isinstance(line, str)],
            }
            evidence.append(
                Evidence(commit, node, tuple(map(tuple, steps)), frozenset(files), tuple(lines))
            )
    output = report(git("rev-parse", "HEAD").strip(), evidence, changed, ddl)
    destination = Path(sys.argv[1])
    destination.with_name("trace.json").write_text(
        json.dumps({"commit": commit, "claims": claims}, ensure_ascii=False) + "\n"
    )
    with destination.open("a") as stream:
        stream.write(output)


if __name__ == "__main__":
    main()
