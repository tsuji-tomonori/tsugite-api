"""全移行段階のスキーマとデータ、および先端の物理テーブルと形式仕様の一致を検証する。"""

import ast
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from tsugite_db.design_names import design_tables
from tsugite_db.session import engine

from tests.support.database_schema import isolated_url

MODELS = Path("tests/formal/tables")
VERSION = "alembic_version"


DIALECTS = [pytest.param("sqlite", marks=pytest.mark.case_detail("SQLiteで全移行を検証する"))]
if os.environ.get("TABLE_TEST_POSTGRES_URL"):
    DIALECTS.append(
        pytest.param("postgres", marks=pytest.mark.case_detail("PostgreSQLで全移行を検証する"))
    )


@pytest.fixture(params=DIALECTS)
def database(request, tmp_path, monkeypatch):
    url = (
        os.environ["TABLE_TEST_POSTGRES_URL"]
        if request.param == "postgres"
        else f"sqlite:///{tmp_path / 'verify.db'}"
    )
    monkeypatch.delenv("DSQL_HOST", raising=False)
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    with isolated_url(url) as test_url:
        monkeypatch.setenv("DATABASE_URL", test_url)
        engine.cache_clear()
        try:
            yield Config("packages/database/alembic.ini"), engine(), url
        finally:
            engine().dispose()
            engine.cache_clear()


def schema(db):
    inspector = sa.inspect(db)
    return {
        name: {
            "columns": {
                col["name"]: (col["type"].compile(dialect=db.dialect), col["nullable"], col["default"])
                for col in inspector.get_columns(name)
            },
            "primary": inspector.get_pk_constraint(name)["constrained_columns"],
            "unique": sorted(
                tuple(key["column_names"]) for key in inspector.get_unique_constraints(name)
            ),
            "indexes": inspector.get_indexes(name),
            "foreign": inspector.get_foreign_keys(name),
            "checks": inspector.get_check_constraints(name),
        }
        for name in inspector.get_table_names()
    }


def declaration(source, name):
    match = re.search(rf"^\s*pure\s+val\s+{name}\b[^=]*=\s*", source, re.MULTILINE)
    assert match, name
    value = source[match.end() :]
    if name == "additions":
        match = re.match(r"\[[^\]]*\]", value, re.DOTALL)
        assert match, name
        return ast.literal_eval(match[0])
    if name in {"uniqueKeys", "backfilled"}:
        match = re.match(r"Set\s*\(([^)]*)\)", value, re.DOTALL)
        assert match, name
        value = "[" + match[1] + "]"
    return json.JSONDecoder().raw_decode(value)[0]


def quint_type(datatype):
    if datatype.startswith("TIMESTAMP"):
        return "DATETIME"
    return datatype


def contracts():
    fields = ("columns", "primaryKey", "uniqueKeys", "createdAt", "additions", "backfilled")
    result = {}
    for path in MODELS.glob("*.qnt"):
        source = re.sub(
            r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/',
            lambda token: token[0] if token[0].startswith('"') else " ",
            path.read_text(),
            flags=re.DOTALL,
        )
        result[path.stem] = {key: declaration(source, key) for key in fields}
    return result


def assert_schema_contract(actual, specs, revision):
    expected = {name for name, spec in specs.items() if revision >= spec["createdAt"]}
    assert set(actual) == expected, revision
    for name, table in actual.items():
        spec = specs[name]
        future = {col for rev, col in spec["additions"] if rev > revision}
        expected_columns = {col for col in spec["columns"] if col.split("|")[0] not in future}
        columns = {
            f"{key}|{quint_type(datatype)}|{'nullable' if nullable else 'required'}"
            for key, (datatype, nullable, _) in table["columns"].items()
        }
        assert columns == expected_columns, (revision, name)
        assert table["primary"] == spec["primaryKey"], (revision, name)
        unique = sorted(tuple(key) for key in spec["uniqueKeys"] if not future.intersection(key))
        assert table["unique"] == unique, (revision, name)


def test_migrated_tables_match_quint(database):
    """移行先端の全物理表で列の型・NULL許容・主キー・一意制約が各形式仕様と一致する。"""
    cfg, db, url = database
    command.upgrade(cfg, "head")
    actual = schema(db)
    head = ScriptDirectory.from_config(cfg).get_current_head()
    assert_schema_contract(actual, contracts(), int(head))
    for name, definition in actual.items():
        source = (MODELS / f"{name}.qnt").read_text()
        expected = (
            declaration(source, "secondaryIndexes") if "pure val secondaryIndexes" in source else []
        )
        secondary = [
            idx["column_names"] for idx in definition["indexes"] if not idx.get("duplicates_constraint")
        ]
        assert sorted(secondary) == sorted(expected), name
    with isolated_url(url if db.dialect.name == "postgresql" else "sqlite://") as reference_url:
        reference = sa.create_engine(reference_url)
        metadata = sa.MetaData()
        for table, _ in design_tables():
            table.to_metadata(metadata)
        metadata.create_all(reference)
        try:
            assert actual == schema(reference)
        finally:
            reference.dispose()


def tables(db):
    metadata = sa.MetaData()
    metadata.reflect(db)
    if VERSION in metadata.tables:
        metadata.remove(metadata.tables[VERSION])
    return metadata.tables


def rows(db):
    with db.connect() as conn:
        return {
            name: [dict(row) for row in conn.execute(sa.select(table)).mappings()]
            for name, table in tables(db).items()
        }


def marker(column, position):
    match column.type.python_type.__name__:
        case "bool":
            return True
        case "int":
            return 50 + position
        case "datetime":
            return datetime(2001, 2, 3, 4, 5, position % 60)
        case "str":
            return f"v{position}"
        case _:
            raise ValueError(f"試験値を定義してください: {column}")


def fill_new_fields(db, previous):
    with db.begin() as conn:
        for name, table in tables(db).items():
            old_columns = previous.get(name, {}).get("columns", {})
            values = {
                c.name: marker(c, position)
                for position, c in enumerate(table.columns)
                if c.name not in old_columns
            }
            if values:
                statement = table.update() if name in previous else table.insert()
                conn.execute(statement.values(**values))


def check_upgrade_data(db, before, specs, revision, started):
    after = rows(db)
    for name, observed in after.items():
        expected = before.get(name, [])
        assert len(observed) == len(expected), (revision, name)
        for old, new in zip(expected, observed, strict=True):
            assert {key: new[key] for key in old} == old, (revision, name)
            for key in new.keys() - old.keys():
                if key in specs[name]["backfilled"]:
                    assert new[key] is not None, (revision, name, key)
                    if (name, key) == ("api_keys", "created"):
                        assert started <= new[key] <= int(time.time())
                else:
                    assert new[key] is None, (revision, name, key)
    assert before.keys() <= after.keys(), revision


def test_each_revision_preserves_data_and_restores_schema(database):
    """各版を一段ずつ適用・取消・再適用し、既存値の保持と追加表・列の値の破棄を確認する。"""
    cfg, db, _ = database
    scripts = ScriptDirectory.from_config(cfg)
    specs = contracts()
    command.ensure_version(cfg)
    for step in reversed(list(scripts.walk_revisions())):
        before_schema, before_data = schema(db), rows(db)
        started = int(time.time())
        command.upgrade(cfg, step.revision)
        upgraded = schema(db)
        assert_schema_contract(upgraded, specs, int(step.revision))
        check_upgrade_data(db, before_data, specs, step.revision, started)
        fill_new_fields(db, before_schema)
        command.downgrade(cfg, step.down_revision or "base")
        restored = schema(db)
        assert {k: v for k, v in restored.items() if k != VERSION} == {
            k: v for k, v in before_schema.items() if k != VERSION
        }, step.revision
        assert rows(db) == before_data, step.revision
        with db.connect() as conn:
            assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == step.down_revision
        started = int(time.time())
        command.upgrade(cfg, step.revision)
        assert schema(db) == upgraded, step.revision
        check_upgrade_data(db, before_data, specs, step.revision, started)
        fill_new_fields(db, before_schema)
        with db.connect() as conn:
            assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == step.revision


def test_credentials_backfill_resumes_before_version_record(tmp_path, monkeypatch):
    """補填を確定して版005の記録前に中断しても、再開で日時・旧値・履歴を上書きしない。"""
    cfg = Config("packages/database/alembic.ini")
    # SQLiteで各文を確定させる。DSQLのDDL制約・並行動作を検証するものではない。
    db = sa.create_engine(f"sqlite:///{tmp_path / 'resume.db'}", isolation_level="AUTOCOMMIT")
    monkeypatch.setattr("tsugite_db.session.engine", lambda: db)
    started, resumed = 1_700_000_000, 1_700_000_010

    def version():
        with db.connect() as conn:
            return conn.scalar(sa.text("SELECT version_num FROM alembic_version"))

    def snapshot():
        data = rows(db)
        return data | {
            name: sorted(data[name], key=lambda item: item["id"])
            for name in ("api_keys", "audit_events")
        }

    class Interrupted(RuntimeError):
        pass

    def stop_before_lease_table(_conn, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith("CREATE TABLE") and "credential_leases" in statement:
            raise Interrupted("補填確定後・貸出表作成前")

    try:
        command.upgrade(cfg, "004")
        old_tables = tables(db)
        with db.connect() as conn:
            conn.execute(
                old_tables["api_keys"].insert(),
                [
                    dict(
                        id=f"fixture-key-{i}",
                        digest=str(i) * 64,
                        project=project,
                        creator=f"fixture-member-{i}",
                        name="確認用の同名",
                        kind="personal",
                        scopes="[]",
                        revoked=i == 1,
                        revision=i,
                    )
                    for i, project in enumerate(("north", "south", "north"), start=1)
                ],
            )
            conn.execute(
                old_tables["audit_events"].insert(),
                [
                    dict(
                        id=f"fixture-audit-{i}",
                        at=datetime(2001, 2, 3, 4, 5, i),
                        actor=f"fixture-member-{i}",
                        project=project,
                        owner=project,
                        asset_id=f"fixture-api-{i}",
                        environment="sandbox",
                        action="publish",
                        detail="合成履歴",
                        request_id=f"fixture-request-{i}",
                    )
                    for i, project in enumerate(("north", "south"), start=1)
                ],
            )
        old_data = snapshot()
        with monkeypatch.context() as clock:
            clock.setattr(time, "time", lambda: started)
            sa.event.listen(db, "before_cursor_execute", stop_before_lease_table)
            try:
                with pytest.raises(Interrupted, match="補填確定後・貸出表作成前"):
                    command.upgrade(cfg, "005")
            finally:
                sa.event.remove(db, "before_cursor_execute", stop_before_lease_table)

        interrupted = snapshot()
        assert version() == "004", "[migration-version-after-interruption]"
        assert set(interrupted) == set(old_data)
        expected_keys = [
            {**key, "mode": None, "config": None, "created": started} for key in old_data["api_keys"]
        ]
        assert interrupted == old_data | {"api_keys": expected_keys}

        with monkeypatch.context() as clock:
            clock.setattr(time, "time", lambda: resumed)
            command.upgrade(cfg, "005")
            assert version() == "005"
            expected = interrupted | {"credential_leases": [], "credential_rules": []}
            assert snapshot() == expected, "[migration-backfill-preserves-completed-values]"
            command.upgrade(cfg, "005")
            assert version() == "005" and snapshot() == expected
    finally:
        db.dispose()
