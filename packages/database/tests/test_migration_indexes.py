"""DSQLの索引構築を再開し、有効化するまで移行を確定しないことを検証する。"""

from unittest.mock import Mock, patch

import pytest
from tsugite_db.migration_indexes import ensure_dsql_index


def test_dsql_index_resumes_without_restarting():
    """構築中の索引は作り直さずに待ち、有効な索引は直ちに再利用する。"""
    conn = Mock()
    conn.scalar.side_effect = [False, "processing", False, "processing", True, True]
    with patch("tsugite_db.migration_indexes.sleep") as pause:
        for _ in range(2):
            ensure_dsql_index(conn, "ix_lookup", "events", ("actor", "at"))
    pause.assert_called_once()
    conn.exec_driver_sql.assert_not_called()


def test_dsql_failed_index_rebuild_requires_valid_catalog():
    """失敗した構築だけを作り直し、再構築に失敗したら移行を停止する。"""
    conn = Mock()
    conn.scalar.side_effect = [False, "failed", False, False, "failed"]
    with pytest.raises(RuntimeError, match="ix_lookup.*failed"):
        ensure_dsql_index(conn, "ix_lookup", "events", ("actor", "at"))
    assert [call.args[0] for call in conn.exec_driver_sql.call_args_list] == [
        'DROP INDEX IF EXISTS "ix_lookup"',
        'CREATE INDEX ASYNC IF NOT EXISTS "ix_lookup" ON "events" ("actor", "at")',
    ]


def test_dsql_pending_index_times_out():
    """新規構築の時間上限に達したら版を進めず、次の呼び出しで再開できる。"""
    conn = Mock()
    conn.scalar.side_effect = [None, False, "submitted"]
    with (
        patch("tsugite_db.migration_indexes.monotonic", side_effect=[0, 721]),
        pytest.raises(RuntimeError, match="submitted"),
    ):
        ensure_dsql_index(conn, "ix_lookup", "events", ("actor", "at"))


def test_provider_inquiry_uses_dsql_index_jobs():
    """移行027では新しい4索引をDSQLの非同期構築で有効化してから進む。"""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    migration = (
        ScriptDirectory.from_config(Config("packages/database/alembic.ini")).get_revision("027").module
    )
    conn = Mock()
    conn.dialect.name = "auroradsql"
    conn.scalar.side_effect = [None, True] * 4
    with patch.object(migration, "op") as op:
        op.get_bind.return_value = conn
        migration.upgrade()
    op.create_table.assert_called_once()
    op.create_index.assert_not_called()
    assert [call.args[0] for call in conn.exec_driver_sql.call_args_list] == [
        'CREATE INDEX ASYNC IF NOT EXISTS "ix_provider_inquiries_requester_at_id" ON "provider_inquiries" ("requester", "at", "id")',
        'CREATE INDEX ASYNC IF NOT EXISTS "ix_provider_inquiries_assignee_at_id" ON "provider_inquiries" ("assignee", "at", "id")',
        'CREATE INDEX ASYNC IF NOT EXISTS "ix_provider_inquiries_asset_owner" ON "provider_inquiries" ("asset_id", "owner")',
        'CREATE INDEX ASYNC IF NOT EXISTS "ix_provider_inquiries_at_id" ON "provider_inquiries" ("at", "id")',
    ]
