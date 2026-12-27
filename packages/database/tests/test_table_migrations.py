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
STOP_REASONS = "stop_reasons"
STOP_REASONS_REVISION = "022"
AUDIT_SNAPSHOT_REVISION = "023"
INVOCATION_SPEC_REVISION = "024"
INTERMEDIATE_REVIEW_REVISION = "025"
INQUIRY_TITLE_REVISION = "026"
PROVIDER_INQUIRY_REVISION = "027"
AUDIT_SNAPSHOT_COLUMNS = {
    "access_rights": {"approval_basis", "approval_request_id", "approval_revision"},
    "invocation_logs": {"spec_release_number", "approval_basis", "approval_request_id"},
}


SCOPED_OPERATION_REVISION = "028"
QUOTA_OBSERVATION_REVISION = "029"
QUOTA_OBSERVATION_COLUMNS = {
    "alert_rules": {"trigger_request_id", "trigger_window"},
    "invocation_logs": {"period_rejection_ref"},
}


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
        assert table["unique"] == unique, f"[migration-unique] {revision} {name}"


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


def fill_new_fields(db, previous, *, leave_empty=None, retain_null=None):
    with db.begin() as conn:
        for name, table in tables(db).items():
            if name == leave_empty:
                continue
            old_columns = previous.get(name, {}).get("columns", {})
            values = {
                c.name: marker(c, position)
                for position, c in enumerate(table.columns)
                if c.name not in old_columns and c.name not in (retain_null or {}).get(name, ())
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
                    assert new[key] is not None, f"[migration-created] {revision} {name} {key}"
                    if (name, key) == ("api_keys", "created"):
                        assert started <= new[key] <= int(time.time())
                else:
                    assert new[key] is None, (revision, name, key)
    assert before.keys() <= after.keys(), revision


def test_each_revision_preserves_data_and_restores_schema(database):
    """全版で往復し、記録保護のある版は新規データが空の状態で従来の行を保つ。"""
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
        if step.revision == STOP_REASONS_REVISION:
            # 以前の全表の試験データは保ったまま、反対側の試験で理由ありの取消を検査する。
            assert STOP_REASONS not in before_schema and STOP_REASONS in upgraded
            fill_new_fields(db, before_schema, leave_empty=STOP_REASONS)
            assert rows(db)[STOP_REASONS] == []
        elif step.revision == AUDIT_SNAPSHOT_REVISION:
            fill_new_fields(db, before_schema, retain_null=AUDIT_SNAPSHOT_COLUMNS)
            observed = rows(db)
            for table, columns in AUDIT_SNAPSHOT_COLUMNS.items():
                assert observed[table] and all(
                    row[name] is None for row in observed[table] for name in columns
                )
        elif step.revision == INVOCATION_SPEC_REVISION:
            fill_new_fields(db, before_schema, retain_null={"invocation_logs": {"spec_api_version"}})
            assert all(row["spec_api_version"] is None for row in rows(db)["invocation_logs"])
        elif step.revision == INTERMEDIATE_REVIEW_REVISION:
            columns = {"review_applicant", "review_purpose", "review_scope", "review_next_stage"}
            fill_new_fields(db, before_schema, retain_null={"audit_events": columns})
            assert all(row[name] is None for row in rows(db)["audit_events"] for name in columns)
        elif step.revision == INQUIRY_TITLE_REVISION:
            fill_new_fields(db, before_schema, retain_null={"inquiries": {"title"}})
            assert all(row["title"] is None for row in rows(db)["inquiries"])
        elif step.revision == PROVIDER_INQUIRY_REVISION:
            assert "provider_inquiries" not in before_schema and "provider_inquiries" in upgraded
            fill_new_fields(db, before_schema, leave_empty="provider_inquiries")
            assert rows(db)["provider_inquiries"] == []
        elif step.revision == SCOPED_OPERATION_REVISION:
            fill_new_fields(db, before_schema, leave_empty="scoped_operation_rules")
            assert rows(db)["scoped_operation_rules"] == []
        elif step.revision == QUOTA_OBSERVATION_REVISION:
            fill_new_fields(db, before_schema, retain_null=QUOTA_OBSERVATION_COLUMNS)
            observed = rows(db)
            assert all(
                row[name] is None
                for table, columns in QUOTA_OBSERVATION_COLUMNS.items()
                for row in observed[table]
                for name in columns
            )
        else:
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


def test_recorded_stop_reasons_refuse_downgrade_without_changing_database(database):
    """停止理由がある移行022は、スキーマ・全データ・版番号を変更せずに取消を拒否する。"""
    cfg, db, _ = database
    step = ScriptDirectory.from_config(cfg).get_revision(STOP_REASONS_REVISION)
    command.upgrade(cfg, step.down_revision)
    fill_new_fields(db, {})
    legacy_data = rows(db)
    assert legacy_data and all(legacy_data.values())
    command.upgrade(cfg, STOP_REASONS_REVISION)
    target = tables(db)[STOP_REASONS]
    with db.begin() as conn:
        conn.execute(
            target.insert().values(
                kind="unit",
                target="fictitious-project",
                request_id="synthetic-stop",
                reason="合成の定期保守",
            )
        )
    before_schema, before_data = schema(db), rows(db)
    assert {name: items for name, items in before_data.items() if name != STOP_REASONS} == legacy_data
    assert before_data[STOP_REASONS][0]["reason"] == "合成の定期保守"
    with pytest.raises(RuntimeError, match="記録済みの停止理由があるため"):
        command.downgrade(cfg, step.down_revision)
    # 失敗した移行トランザクションの外から、スキーマと全行を改めて読む。
    assert schema(db) == before_schema
    assert rows(db) == before_data
    with db.connect() as conn:
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == STOP_REASONS_REVISION


def test_recorded_invocation_snapshot_refuses_downgrade_without_changes(database):
    """公開版と承認を記録した移行023は、各行・スキーマ・版を保ったまま取消を拒否する。"""
    cfg, db, _ = database
    step = ScriptDirectory.from_config(cfg).get_revision(AUDIT_SNAPSHOT_REVISION)
    command.upgrade(cfg, step.down_revision)
    fill_new_fields(db, {})
    old_rows = rows(db)
    old_schema = schema(db)
    command.upgrade(cfg, AUDIT_SNAPSHOT_REVISION)
    check_upgrade_data(db, old_rows, contracts(), AUDIT_SNAPSHOT_REVISION, int(time.time()))
    fill_new_fields(db, old_schema)
    before_schema, before_rows = schema(db), rows(db)
    with pytest.raises(RuntimeError, match="実行時の公開版と利用承認の記録があるため"):
        command.downgrade(cfg, step.down_revision)
    assert schema(db) == before_schema
    assert rows(db) == before_rows
    with db.connect() as conn:
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == AUDIT_SNAPSHOT_REVISION


def test_recorded_inquiry_title_refuses_downgrade_without_changes(database):
    """移行026は旧受付の件名を補わず、件名を保存した後に消す移行を禁止する。"""
    cfg, db, _ = database
    step = ScriptDirectory.from_config(cfg).get_revision(INQUIRY_TITLE_REVISION)
    command.upgrade(cfg, step.down_revision)
    fill_new_fields(db, {})
    old_rows = rows(db)
    old_schema = schema(db)
    command.upgrade(cfg, INQUIRY_TITLE_REVISION)
    check_upgrade_data(db, old_rows, contracts(), INQUIRY_TITLE_REVISION, int(time.time()))
    fill_new_fields(db, old_schema)
    before_schema, before_rows = schema(db), rows(db)
    assert before_rows["inquiries"][0]["title"]
    with pytest.raises(RuntimeError, match="件名を保存した問い合わせがあるため"):
        command.downgrade(cfg, step.down_revision)
    assert schema(db) == before_schema
    assert rows(db) == before_rows
    with db.connect() as conn:
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == INQUIRY_TITLE_REVISION


@pytest.mark.parametrize(
    ("revision", "table", "column", "message"),
    [
        pytest.param(
            INVOCATION_SPEC_REVISION,
            "invocation_logs",
            "spec_api_version",
            "実行時の仕様バージョン",
            id="invocation-spec",
        ),
        pytest.param(
            INTERMEDIATE_REVIEW_REVISION,
            "audit_events",
            "review_applicant",
            "途中承認の記録",
            id="intermediate-review",
        ),
    ],
)
def test_recorded_new_audit_fields_refuse_downgrade(database, revision, table, column, message):
    """新しい監査事実が存在する状態では列の削除を拒否し、全行と版を守る。"""
    cfg, db, _ = database
    step = ScriptDirectory.from_config(cfg).get_revision(revision)
    command.upgrade(cfg, step.down_revision)
    fill_new_fields(db, {})
    old_rows = rows(db)
    old_schema = schema(db)
    command.upgrade(cfg, revision)
    check_upgrade_data(db, old_rows, contracts(), revision, int(time.time()))
    fill_new_fields(db, old_schema)
    before_schema, before_rows = schema(db), rows(db)
    assert before_rows[table][0][column]
    with pytest.raises(RuntimeError, match=message):
        command.downgrade(cfg, step.down_revision)
    assert schema(db) == before_schema and rows(db) == before_rows
    with db.connect() as conn:
        assert conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == revision


def test_provider_inquiry_history_prevents_a_destructive_downgrade(database):
    """提供元の受付履歴がある限り、移行027を下げても履歴・スキーマを消さない。"""
    cfg, db, _ = database
    command.upgrade(cfg, PROVIDER_INQUIRY_REVISION)
    table = sa.Table("provider_inquiries", sa.MetaData(), autoload_with=db)
    with db.begin() as conn:
        conn.execute(
            table.insert().values(
                id="1" * 32,
                requester="synthetic-member",
                asset_id="2" * 32,
                owner="synthetic-project",
                asset_name="合成API",
                title="合成問い合わせ",
                question="代表の問い合わせ本文です。",
                at=datetime.fromtimestamp(1798045200),
                confirmed=False,
                revision=1,
            )
        )
    before_schema, before_rows = schema(db), rows(db)
    with pytest.raises(RuntimeError, match="保存済みの提供元への問い合わせ"):
        command.downgrade(cfg, INQUIRY_TITLE_REVISION)
    assert schema(db) == before_schema
    assert rows(db) == before_rows
    with db.connect() as conn:
        assert (
            conn.scalar(sa.text("SELECT version_num FROM alembic_version")) == PROVIDER_INQUIRY_REVISION
        )


def test_scoped_operation_rule_refuses_downgrade_without_changes(database):
    """対象範囲で有効な制限がある間は、表も既存値も残す。"""
    cfg, db, _ = database
    command.upgrade(cfg, SCOPED_OPERATION_REVISION)
    with db.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO scoped_operation_rules (asset_id, environment, project, subject, ops, revision) "
            "VALUES ('synthetic', 'sandbox', 'finance', 'consumer', '[]', 1)"
        )
    before = schema(db), rows(db)
    with pytest.raises(RuntimeError, match="適用中の操作制限がある"):
        command.downgrade(cfg, str(int(SCOPED_OPERATION_REVISION) - 1).zfill(3))
    assert (schema(db), rows(db)) == before


def test_quota_observation_refuses_downgrade_without_changes(database):
    """確定した期間上限の観測がある間は、列も既存値も残す。"""
    cfg, db, _ = database
    command.upgrade(cfg, str(int(QUOTA_OBSERVATION_REVISION) - 1).zfill(3))
    fill_new_fields(db, {})
    command.upgrade(cfg, QUOTA_OBSERVATION_REVISION)
    with db.begin() as conn:
        conn.exec_driver_sql("UPDATE alert_rules SET trigger_window=10")
    before = schema(db), rows(db)
    with pytest.raises(RuntimeError, match="上限の観測記録がある"):
        command.downgrade(cfg, str(int(QUOTA_OBSERVATION_REVISION) - 1).zfill(3))
    assert (schema(db), rows(db)) == before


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


def test_interrupted_revision_matrix(database):
    """全版のDDL・補填・版記録ごとに確定の前後を切断し、別接続での再開・退避復元・二重起動を照合する。"""
    import subprocess

    from tests.support.migration_resumption import exercise

    cfg, db, _ = database
    specs = contracts()

    def check(database, number):
        assert_schema_contract(schema(database), specs, number)

    setup, reports = exercise(db.execution_options(isolation_level="AUTOCOMMIT"), check)
    scripts = ScriptDirectory.from_config(cfg)
    assert set(reports) == {step.revision for step in scripts.walk_revisions()}, (
        "[migration-resumption-coverage]"
    )
    from tests.support.migration_report import validate

    data = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "dialect": db.dialect.name,
        "bootstrap": setup,
        "revisions": reports,
    }
    validate(data, data["commit"], data["dialect"], specs)
    if output := os.environ.get("MIGRATION_TRACES"):
        path = Path(output) / f"interruptions-{db.dialect.name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
