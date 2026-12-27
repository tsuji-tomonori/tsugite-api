"""CloudFormationによる配備時にデータベースを更新し、削除時もカタログと監査履歴を保持する。"""

import json
import os
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from tsugite_db.migration_columns import column_names
from tsugite_db.models import Asset, AssetRoute, Base, Event
from tsugite_db.session import engine
from tsugite_logging import lambda_entry

from app.core.diagnostics import emit
from app.core.releases import record_release
from app.core.spec_yaml import load_spec


@lambda_entry
def handler(event, context):
    try:
        result = migrate(event)
        emit(
            "schema.migration",
            source="migration",
            operation=event.get("RequestType"),
            request_id=event.get("RequestId"),
        )
        return result
    except Exception as exc:
        emit(
            "schema.migration_failed",
            source="migration",
            failed=True,
            exception=exc,
            operation=event.get("RequestType"),
            request_id=event.get("RequestId") or getattr(context, "aws_request_id", None),
            reason=type(exc).__name__,
        )
        raise


def require_schema(conn, config):
    """版記録だけが進んだ場合や非同期索引が未完成の場合に、実行権限と配備の更新を止める。"""
    head = ScriptDirectory.from_config(config).get_current_head()
    versions = list(conn.scalars(text("SELECT version_num FROM alembic_version")))
    if not head or versions != [head]:
        raise RuntimeError("移行の完了版を確認できません")
    tables = Base.metadata.sorted_tables
    for table in tables:
        missing = set(table.columns.keys()) - column_names(conn, table.name)
        if missing:
            raise RuntimeError(f"移行未完了の列 {table.name}: {sorted(missing)}")
    if conn.dialect.name == "auroradsql":
        valid = set(
            conn.scalars(
                text(
                    "SELECT c.relname FROM pg_catalog.pg_index i "
                    "JOIN pg_catalog.pg_class c ON c.oid = i.indexrelid "
                    "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'public' AND i.indisvalid"
                )
            )
        )
    else:
        catalog = inspect(conn)
        valid = {idx["name"] for table in tables for idx in catalog.get_indexes(table.name)}
    missing = {idx.name for table in tables for idx in table.indexes} - valid
    if missing:
        raise RuntimeError(f"構築未完了の索引 {sorted(map(str, missing))}")


def migrate(event):
    result = {"PhysicalResourceId": "tsugite-catalog-schema"}
    if event["RequestType"] == "Delete":
        return result
    root = Path(os.getenv("LAMBDA_TASK_ROOT", "."))
    config = Config(str(root / "alembic.ini"))
    command.upgrade(config, "head")
    arn = event["ResourceProperties"]["RuntimeRoleArn"]
    chat_arn = event["ResourceProperties"].get("ChatRoleArn")
    role_pattern = r"arn:[a-z0-9-]+:iam::[0-9]{12}:role/[A-Za-z0-9+=,.@_/-]+"
    if not re.fullmatch(role_pattern, arn) or (chat_arn and not re.fullmatch(role_pattern, chat_arn)):
        raise ValueError("Invalid IAM role")
    with engine().connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        require_schema(conn, config)
        if not conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname='tsugite_app'")):
            conn.exec_driver_sql("CREATE ROLE tsugite_app WITH LOGIN")
        conn.exec_driver_sql(f"AWS IAM GRANT tsugite_app TO '{arn}'")
        # DSQL protects the public schema, and its USAGE is inherited through PUBLIC.
        conn.exec_driver_sql(
            "GRANT SELECT, INSERT, UPDATE ON assets, access_rights, portal_members, alert_rules, directory_tree, affiliations, api_keys, credential_leases, credential_rules, inquiries, provider_inquiries, upstream_limits TO tsugite_app"
        )
        conn.exec_driver_sql(
            "GRANT SELECT, INSERT ON catalog_activity, spec_releases, audit_events, invocation_logs, notices, notice_reads, invocation_units, asset_routes, stop_reasons TO tsugite_app"
        )
        conn.exec_driver_sql("GRANT SELECT, INSERT, UPDATE ON portal_member_profiles TO tsugite_app")
        conn.exec_driver_sql(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON scoped_operation_rules TO tsugite_app"
        )
        conn.exec_driver_sql(
            "GRANT DELETE ON access_rights, affiliations, alert_rules, credential_rules, upstream_limits TO tsugite_app"
        )
        if chat_arn:
            if not conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname='tsugite_chat'")):
                conn.exec_driver_sql("CREATE ROLE tsugite_chat WITH LOGIN")
            conn.exec_driver_sql(f"AWS IAM GRANT tsugite_chat TO '{chat_arn}'")
            conn.exec_driver_sql("GRANT SELECT ON assets, asset_routes TO tsugite_chat")
    if sample := event["ResourceProperties"].get("CatalogSample"):
        with Session(engine()) as db, db.begin():
            install_catalog_sample(db, sample, root / "catalog-sample.yaml", event["RequestId"])
    return result


def install_catalog_sample(db, sample, spec_path, request_id):
    if db.get(Asset, sample["id"]) is not None:
        return
    yaml_text = spec_path.read_text(encoding="utf-8")
    spec = load_spec(yaml_text)
    row = Asset(
        id=sample["id"],
        name=sample["name"],
        summary=spec["info"]["description"],
        owner="supply",
        route=AssetRoute(slug=sample["slug"]),
        base_path="/" + sample["product"],
        spec=yaml_text,
        targets=json.dumps({"sandbox": sample["target"]}),
        published=True,
    )
    db.add(row)
    record_release(db, row)
    db.add(
        Event(
            actor="cloudformation",
            owner=row.owner,
            asset_id=row.id,
            action="publish",
            project=row.owner,
            environment="sandbox",
            detail="標準構成の配備サンプルを初期登録",
            request_id=request_id,
        )
    )
