"""移行時は public のスキーマ権限を変更せず、実行ロールに対象テーブルの権限を付与する。"""

from collections import defaultdict
from unittest.mock import MagicMock

import pytest
from app import migrate

from tests.support.table_crud import model_operations


@pytest.mark.parametrize(
    "chat",
    [
        pytest.param(
            False, id="runtime", marks=pytest.mark.case_detail("既存の実行ロールだけを設定する")
        ),
        pytest.param(True, id="chat", marks=pytest.mark.case_detail("チャット用の読取ロールも設定する")),
    ],
)
def test_grants_public_tables_without_altering_the_schema(monkeypatch, chat):
    """移行時は public のスキーマ権限を変更せず、実行ロールに対象テーブルの権限を付与する"""
    engine = MagicMock()
    upgrade = MagicMock()
    monkeypatch.setattr(migrate, "engine", engine)
    monkeypatch.setattr(migrate.command, "upgrade", upgrade)
    verified = MagicMock()
    monkeypatch.setattr(migrate, "require_schema", verified)
    connection = engine.return_value.connect.return_value.execution_options.return_value
    conn = connection.__enter__.return_value
    conn.scalar.return_value = None

    arn = "arn:aws:iam::123456789012:role/tsugite-runtime"
    event = {"RequestType": "Create", "ResourceProperties": {"RuntimeRoleArn": arn}}
    chat_arn = "arn:aws:iam::123456789012:role/tsugite-chat"
    if chat:
        event["ResourceProperties"]["ChatRoleArn"] = chat_arn
    result = migrate.handler(event, None)

    assert result == {"PhysicalResourceId": "tsugite-catalog-schema"}
    assert upgrade.call_args.args[1] == "head"
    assert verified.call_count == 1, "[guard-before-grant]"
    verified.assert_called_once_with(conn, upgrade.call_args.args[0])
    statements = [call.args[0] for call in conn.exec_driver_sql.call_args_list]
    assert "CREATE ROLE tsugite_app WITH LOGIN" in statements
    assert f"AWS IAM GRANT tsugite_app TO '{arn}'" in statements
    assert all("ON SCHEMA public" not in statement for statement in statements)
    operations = {"SELECT": "R", "INSERT": "C", "UPDATE": "U", "DELETE": "D"}
    granted = defaultdict(set)
    for sql in statements:
        if sql.startswith("GRANT ") and sql.endswith(" TO tsugite_app"):
            privileges, tables = sql.removeprefix("GRANT ").removesuffix(" TO tsugite_app").split(" ON ")
            for table in tables.split(", "):
                granted[table].update(operations[priv] for priv in privileges.split(", "))
    assert granted == {table: ops for table, ops in model_operations().items() if ops}
    chat_grants = [s for s in statements if s.startswith("GRANT ") and s.endswith(" TO tsugite_chat")]
    assert chat_grants == (["GRANT SELECT ON assets, asset_routes TO tsugite_chat"] if chat else [])
    assert (f"AWS IAM GRANT tsugite_chat TO '{chat_arn}'" in statements) == chat


def test_catalog_sample_is_installed_once(portal, tmp_path):
    """標準構成の商品を実仕様・検証環境で公開し、再配備では掲載取り下げと既存商品の状態を保つ。"""
    import json
    import tomllib
    from pathlib import Path

    from app.core.spec_yaml import dump_spec
    from sample_api.apis.parcel_tracking import app
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session
    from tsugite_db.models import Asset, Event, SpecRelease
    from tsugite_db.session import engine

    from tests.support.catalog import FORM, headers

    sample = tomllib.loads(Path("deploy/config/catalog-sample.toml").read_text())
    sample["target"] = "stock-sandbox"
    spec_path = tmp_path / "catalog-sample.yaml"
    spec_path.write_bytes(dump_spec(app.openapi()).encode())
    existing = (
        portal.post("/api/apis", headers=headers(portal, "provider"), json=FORM)
        .raise_for_status()
        .json()
    )
    with Session(engine()) as db, db.begin():
        migrate.install_catalog_sample(db, sample, spec_path, "first")
    consumer = headers(portal, "consumer")
    row = portal.get("/api/apis/" + sample["id"], headers=consumer).raise_for_status().json()
    assert (row["id"], row["name"], row["slug"], row["published"]) == (
        sample["id"],
        sample["name"],
        sample["slug"],
        True,
    )
    assert row["spec"] == app.openapi() and row["base_path"] == "/parcel-tracking"
    with Session(engine()) as db, db.begin():
        asset = db.get_one(Asset, sample["id"])
        assert json.loads(asset.targets) == {"sandbox": "stock-sandbox"}
        asset.published = False
    with Session(engine()) as db, db.begin():
        migrate.install_catalog_sample(db, sample, spec_path, "again")
    with Session(engine()) as db:
        assert db.get_one(Asset, sample["id"]).published is False
        original = db.get_one(Asset, existing["id"])
        assert not original.published and original.revision == existing["revision"]
        assert (
            db.scalar(
                select(func.count()).select_from(SpecRelease).where(SpecRelease.asset_id == sample["id"])
            )
            == 1
        )
        assert list(db.scalars(select(Event.request_id).where(Event.asset_id == sample["id"]))) == [
            "first"
        ]


def test_partial_migration_is_not_published(monkeypatch, tmp_path):
    """移行途中の例外、先行した版記録、欠けた列や索引を権限付与と初期登録の前で拒否する。"""
    import sqlalchemy as sa
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config("packages/database/alembic.ini")
    scripts = ScriptDirectory.from_config(cfg)
    current = scripts.get_current_head()
    event = {
        "RequestType": "Update",
        "ResourceProperties": {
            "RuntimeRoleArn": "arn:aws:iam::123456789012:role/tsugite-runtime",
            "CatalogSample": {"id": "sample"},
        },
    }
    db = sa.create_engine(f"sqlite:///{tmp_path / 'publication.db'}", isolation_level="AUTOCOMMIT")
    monkeypatch.setattr("tsugite_db.session.engine", lambda: db)
    monkeypatch.setattr(migrate, "engine", lambda: db)
    monkeypatch.setenv("LAMBDA_TASK_ROOT", "packages/database")
    statements = []

    def before(conn, cursor, statement, parameters, context, many):
        statements.append(statement)
        if statement.startswith("UPDATE api_keys SET created"):
            raise RuntimeError("補填前に切断")

    sa.event.listen(db, "before_cursor_execute", before)
    try:
        with pytest.raises(RuntimeError, match="補填前"):
            migrate.migrate(event)
        with db.connect() as conn, pytest.raises(RuntimeError, match="完了版"):
            migrate.require_schema(conn, cfg)
        command.stamp(cfg, current)
        try:
            migrate.migrate(event)
        except RuntimeError as exc:
            assert "移行未完了の列" in str(exc)
        else:
            assert False, "[premature-publication]"
        assert not any("pg_roles" in sql or "GRANT " in sql for sql in statements)
    finally:
        sa.event.remove(db, "before_cursor_execute", before)
    command.stamp(cfg, "004")
    command.upgrade(cfg, "head")
    try:
        with db.connect() as conn:
            migrate.require_schema(conn, cfg)
            conn.exec_driver_sql("DROP INDEX ix_portal_members_username")
            try:
                migrate.require_schema(conn, cfg)
            except RuntimeError as exc:
                assert "ix_portal_members_username" in str(exc)
            else:
                assert False, "[missing-release-index]"
    finally:
        db.dispose()


def test_dsql_catalog_blocks_unfinished_index():
    """DSQLで全列が見えても、有効な索引に不足があれば移行完了にしない。"""
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from tsugite_db.models import Base

    cfg = Config("packages/database/alembic.ini")
    head = ScriptDirectory.from_config(cfg).get_current_head()
    connection = MagicMock()
    connection.dialect.name = "auroradsql"
    ready = {idx.name for table in Base.metadata.sorted_tables for idx in table.indexes}

    def scalars(query, params=None):
        if "alembic_version" in str(query):
            return [head]
        if "pg_catalog.pg_attribute" in str(query):
            return list(Base.metadata.tables[params["table"]].columns.keys())
        assert "pg_catalog.pg_index" in str(query) and "i.indisvalid" in str(query)
        return sorted(ready)

    connection.scalars.side_effect = scalars
    migrate.require_schema(connection, cfg)
    ready.remove("ix_invocation_logs_period_rejection_ref")
    with pytest.raises(RuntimeError, match="ix_invocation_logs_period_rejection_ref"):
        migrate.require_schema(connection, cfg)
