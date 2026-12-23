"""DB定義がモデルと一致し、旧版のデータを移行できる。"""

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from tsugite_db.session import engine


def test_schema_matches_models_and_replays(tmp_path, monkeypatch):
    """DB定義がモデルと一致し、旧版のデータを移行できる"""
    from tsugite_db.models import Base

    cfg = Config("packages/database/alembic.ini")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "migration.db"))
    engine.cache_clear()
    command.upgrade(cfg, "head")
    db = engine()
    schema = inspect(db)
    for table in Base.metadata.sorted_tables:
        assert {col["name"] for col in schema.get_columns(table.name)} == set(table.columns.keys())
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "001")
    with db.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO assets (id,owner,name,summary,spec,targets,published,revision) VALUES (:id,:owner,:name,:summary,:spec,:targets,:published,1)"
            ),
            dict(
                id="before",
                owner="p",
                name="旧版",
                summary="用途",
                spec="{}",
                targets="{}",
                published=False,
            ),
        )
    command.upgrade(cfg, "004")
    with db.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO api_keys (id,digest,project,creator,name,kind,scopes,revoked,revision) "
                "VALUES ('old-key','existing-digest','finance','reader','既存キー','shared','[]',false,1)"
            )
        )
    command.upgrade(cfg, "head")
    with db.connect() as conn:
        legacy = conn.execute(text("SELECT mode,created,digest FROM api_keys WHERE id='old-key'")).one()
        assert legacy.mode is None and legacy.created > 0 and legacy.digest == "existing-digest"
        head = ScriptDirectory.from_config(cfg).get_current_head()
        assert head and list(conn.scalars(text("select version_num from alembic_version"))) == [head]
        assert conn.execute(text("select name,base_path from assets where id='before'")).one() == (
            "旧版",
            None,
        )
    with db.begin() as conn:
        conn.execute(text("INSERT INTO asset_routes (asset_id, slug) VALUES ('before', 'inventory')"))
    with db.begin() as conn, pytest.raises(IntegrityError):
        conn.execute(text("INSERT INTO asset_routes (asset_id, slug) VALUES ('another', 'inventory')"))
    db.dispose()
    engine.cache_clear()


def test_schema_upgrade_can_resume_after_all_ddl(tmp_path, monkeypatch):
    """DDLが完了して版番号の記録だけが失われた場合も、データを保持して再適用できる。"""
    cfg = Config("packages/database/alembic.ini")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "resume.db"))
    engine.cache_clear()
    try:
        command.upgrade(cfg, "head")
        with engine().begin() as conn:
            conn.execute(text("INSERT INTO asset_routes (asset_id,slug) VALUES ('saved','stock')"))
        command.stamp(cfg, "base")
        command.upgrade(cfg, "head")
        with engine().connect() as conn:
            assert conn.scalar(text("SELECT slug FROM asset_routes WHERE asset_id='saved'")) == "stock"
            assert (
                conn.scalar(text("SELECT version_num FROM alembic_version"))
                == ScriptDirectory.from_config(cfg).get_current_head()
            )
    finally:
        engine().dispose()
        engine.cache_clear()


def test_stop_reason_upgrade_keeps_old_events_and_protects_recorded_reasons(tmp_path, monkeypatch):
    """旧イベントに理由を補わず、理由を書いた後は破棄する移行を拒否する。"""
    from sqlalchemy.orm import Session
    from tsugite_db.models import StopReason

    cfg = Config("packages/database/alembic.ini")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "stop-reasons.db"))
    engine.cache_clear()
    try:
        command.upgrade(cfg, "021")
        # 移行021の実際の列にだけ旧履歴を書き、新しいORMの列を前提にしない。
        with engine().begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO audit_events "
                    "(id, at, actor, owner, asset_id, environment, project, action, detail, request_id) "
                    "VALUES (:id, :at, :actor, '', '', '', :project, :action, :detail, :request_id)"
                ),
                dict(
                    id="legacy-audit-event",
                    at="2026-11-23 09:57:09",
                    actor="admin",
                    project="project",
                    action="unit.stop",
                    detail="旧プロジェクト名",
                    request_id="old",
                ),
            )
        command.upgrade(cfg, "022")
        command.stamp(cfg, "021")
        command.upgrade(cfg, "022")
        with engine().connect() as conn:
            assert conn.execute(text("SELECT detail, request_id FROM audit_events")).one() == (
                "旧プロジェクト名",
                "old",
            )
            assert conn.scalar(text("SELECT count(*) FROM stop_reasons")) == 0
        command.downgrade(cfg, "021")
        command.upgrade(cfg, "022")
        with Session(engine()) as session, session.begin():
            session.add(StopReason(kind="unit", target="project", request_id="new", reason="合成保守"))
        with pytest.raises(RuntimeError, match="記録済みの停止理由"):
            command.downgrade(cfg, "021")
        with engine().connect() as conn:
            assert conn.scalar(text("SELECT reason FROM stop_reasons")) == "合成保守"
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "022"
    finally:
        engine().dispose()
        engine.cache_clear()
