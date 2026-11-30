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
