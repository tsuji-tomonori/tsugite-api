"""移行試験専用の二つの方言で、合法な複数行とスキーマ・全列の退避と復元を扱う。"""

import json
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import sqlalchemy as sa

from tests.support.database_schema import isolated_url

VERSION = "alembic_version"


def value(table, column, i):
    """同名、別の組織、重複しない一意列、NULLと非NULL、時刻・整数の端を含む試験値を作る。"""
    field = column.name
    project = ("north", "south", "north")[i]
    key = f"item-{i}"
    user = f"member-{i}"
    if column.nullable and i == 0:
        return None
    if isinstance(column.type, sa.Boolean):
        return field in {"published", "active", "enabled"} or (field == "revoked" and i == 1)
    if isinstance(column.type, sa.DateTime):
        return datetime(2000, 2, 29, 23, 59, 50 + i + (3 if field == "answered_at" else 0), tzinfo=UTC)
    if isinstance(column.type, sa.Integer):
        if field in {"revision", "number", "spec_release_number", "approval_revision"}:
            return i + 1
        if field == "issued":
            return 10 + i
        if field == "refresh_at":
            return 30 + i
        if field == "expires":
            return 60 + i
        if table == "invocation_logs" and field == "status":
            return (200, 403, 502)[i]
        if field in {"duration_ms", "scheduled_us"}:
            return (0, 1, 2147483647)[i]
        return 10 + i
    if not isinstance(column.type, sa.String):
        raise ValueError(f"{table}.{field}: 試験値の指定が必要です")
    if field == "id":
        if table in ("access_rights", "alert_rules"):
            return f"{key}/{project}/sandbox"
        if table == "notices":
            return f"notice-{i}"
        if table == "api_keys":
            return f"key-{i}"
        return key
    if field == "kind":
        return {"api_keys": "personal", "catalog_activity": "visit", "stop_reasons": "project"}.get(
            table, "user"
        )
    if field == "units":
        return "[]" if table == "catalog_activity" else "{}"
    if field in {
        "subject",
        "actor",
        "creator",
        "applicant",
        "assignee",
        "sender",
        "requester",
        "target_subject",
        "review_applicant",
    }:
        return user
    if field in {
        "config",
        "policy",
        "spec",
        "offers",
        "submission",
        "manifest",
        "diagnostics",
        "publication_request",
        "retirements",
    }:
        return "{}"
    if field in {"ops", "scopes", "tags", "projects"}:
        return "[]"
    common = {
        "slug": f"lookup-{i}",
        "name": "同名の申請",
        "asset_name": "同名の申請",
        "status": "approved",
        "asset_id": key,
        "project": project,
        "owner": "supply",
        "environment": "sandbox",
        "digest": str(i + 1) * 64,
        "unit_id": project,
        "target": f"target-{i}",
        "request_id": f"request-{i}",
        "approval_request_id": f"request-{i}",
        "key_id": f"key-{i}",
        "notice_id": f"notice-{i}",
        "action": "approve",
        "approval_basis": "manual",
        "method": "GET",
        "operation": "/items",
        "username": f"{user}@example.test",
        "email": f"{user}@example.test",
        "mode": "bearer",
        "role": "member",
        "review_scope": "project",
        "targets": json.dumps({"sandbox": "sample-sandbox"}),
        "base_path": "/items",
        "nonce": str(i + 1) * 32,
        "detail": "同じ件名の履歴",
        "question": "利用条件を確認する",
    }
    return common.get(field, f"v{i}")


def seed(db, before, metadata):
    """直前の版から存在する行は保ち、増えた表・列だけに異なる利用者のデータを置く。"""
    with db.begin() as conn:
        for table in metadata.sorted_tables:
            name = table.name
            if name == VERSION:
                continue
            if name not in before.rows:
                conn.execute(
                    table.insert(),
                    [{c.name: value(name, c, i) for c in table.columns} for i in range(3)],
                )
                continue
            added = [
                c
                for c in table.columns
                if c.name not in before.rows[name][0] and (name, c.name) != ("api_keys", "created")
            ]
            if not added:
                continue
            for i, row in enumerate(before.rows[name]):
                predicate = sa.and_(*(c == row[c.name] for c in table.primary_key))
                conn.execute(
                    table.update().where(predicate).values({c.name: value(name, c, i) for c in added})
                )


def catalog(conn):
    """物理カタログで列・既定値・一意性・主キー・索引を調べる。削除済みの物理列番号は比較しない。"""
    if conn.dialect.name == "sqlite":
        tables = list(
            conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).scalars()
        )
        columns = list(
            conn.exec_driver_sql(
                "SELECT m.name,c.name,c.type,c.[notnull],c.dflt_value,c.pk FROM sqlite_master m, pragma_table_info(m.name) c "
                "WHERE m.type='table' AND m.name NOT LIKE 'sqlite_%' ORDER BY m.name,c.name"
            )
        )
        indexes = list(
            conn.exec_driver_sql(
                "SELECT m.name,i.name,i.[unique],i.origin,f.seqno,f.name FROM sqlite_master m, pragma_index_list(m.name) i, pragma_index_info(i.name) f "
                "WHERE m.type='table' AND m.name NOT LIKE 'sqlite_%' ORDER BY m.name,i.name,f.seqno"
            )
        )
    elif conn.dialect.name == "postgresql":
        tables = list(
            conn.exec_driver_sql(
                "SELECT tablename FROM pg_tables WHERE schemaname=current_schema() ORDER BY tablename"
            ).scalars()
        )
        columns = list(
            conn.exec_driver_sql(
                "SELECT table_name,column_name,data_type,character_maximum_length,is_nullable,column_default "
                "FROM information_schema.columns WHERE table_schema=current_schema() ORDER BY table_name,column_name"
            )
        )
        indexes = list(
            conn.exec_driver_sql(
                "SELECT tablename,indexname,replace(indexdef,' ON '||quote_ident(current_schema())||'.',' ON ') FROM pg_indexes WHERE schemaname=current_schema() ORDER BY tablename,indexname"
            )
        )
    else:
        raise ValueError(conn.dialect.name)
    return tables, tuple(map(tuple, columns)), tuple(map(tuple, indexes))


@dataclass(frozen=True)
class State:
    columns: tuple
    indexes: tuple
    rows: dict

    @property
    def version(self):
        return [row["version_num"] for row in self.rows.get(VERSION, ())]

    def digest(self):
        serial = json.dumps([self.columns, self.indexes, self.rows], sort_keys=True, default=str)
        return sha256(serial.encode()).hexdigest()


def snapshot(conn):
    tables, columns, indexes = catalog(conn)
    rows = {}
    for name in tables:
        quoted = conn.dialect.identifier_preparer.quote_identifier(name)
        records = conn.exec_driver_sql(f"SELECT * FROM {quoted}").mappings()
        rows[name] = sorted(
            (dict(row) for row in records), key=lambda r: json.dumps(r, sort_keys=True, default=str)
        )
    return State(columns, indexes, rows)


def read(db):
    with db.connect() as conn:
        return snapshot(conn)


def verify_state(actual, expected, context):
    if actual == expected:
        return
    changed = [
        n
        for n in sorted(set(actual.rows) | set(expected.rows))
        if expected.rows.get(n) != actual.rows.get(n)
    ]
    raise ValueError(
        f"{context}: 版 {actual.version} 期待 {expected.version}、列差 {actual.columns != expected.columns}、索引差 {actual.indexes != expected.indexes}、行差 {changed}"
    )


class Backup:
    """SQLiteのバックアップ、またはPostgreSQLの一時スキーマで、隔離された別DBへ復元する。"""

    def __init__(self, db):
        self.state = read(db)
        self.metadata = sa.MetaData()
        self.metadata.reflect(db)
        self.backend = db.dialect.name
        if self.backend == "sqlite":
            with db.connect() as source:
                self.contents = (
                    source.connection.driver_connection.serialize() if self.state.rows else b""
                )
        else:
            self.url = db.url.render_as_string(hide_password=False)
            if db.dialect.server_version_info < (15,):
                # 14の一意制約では暗黙のNULLS DISTINCTを再作成時も省略する。
                for table in self.metadata.sorted_tables:
                    for key in (*table.indexes, *table.constraints):
                        if key.dialect_kwargs.get("postgresql_nulls_not_distinct") is False:
                            key.dialect_kwargs["postgresql_nulls_not_distinct"] = None

    @contextmanager
    def restore(self):
        if self.backend == "sqlite":
            with TemporaryDirectory() as temp:
                file = Path(temp) / "recovery.sqlite"
                file.write_bytes(self.contents)
                db = sa.create_engine("sqlite:///" + str(file), isolation_level="AUTOCOMMIT")
                try:
                    yield db
                finally:
                    db.dispose()
        else:
            with isolated_url(self.url) as url:
                db = sa.create_engine(url)
                try:
                    with db.begin() as conn:
                        self.metadata.create_all(conn, checkfirst=False)
                        for table in self.metadata.sorted_tables:
                            if records := self.state.rows[table.name]:
                                conn.execute(table.insert(), records)
                    yield db.execution_options(isolation_level="AUTOCOMMIT")
                finally:
                    db.dispose()
