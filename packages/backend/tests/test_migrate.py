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
