"""公開済みのバックエンドを旧DB・移行済みDBと組み合わせ、切り戻し前後の確定行を照合する。"""

import json
import os
from contextlib import contextmanager

import httpx
import sqlalchemy as sa
from alembic.config import Config
from app.migrate import require_schema

from packages.database.tests.test_table_migrations import schema
from tests.recovery.contracts import states
from tests.recovery.releases import check_compatibility, database_revision, git, release_tags, released
from tests.support.catalog import FORM, approved, headers, publish_asset
from tests.support.migration_state import Backup, read, verify_state
from tests.support.portal_server import ROOT, serve_portal


@contextmanager
def client(db, version, *, upgrade=False):
    env = {
        name: value
        for name, value in os.environ.items()
        if name
        not in {"PYTHONPATH", "VIRTUAL_ENV", "AWS_LAMBDA_FUNCTION_NAME", "DSQL_HOST", "DSQL_USER"}
    }
    env.update(TSUGITE_DEMO="1", DATABASE_URL=str(db.url))
    with (
        serve_portal(env, **version, migrate=upgrade, startup_timeout=60) as url,
        httpx.Client(base_url=url, trust_env=False, timeout=30) as api,
    ):
        yield api, headers(api, "provider"), headers(api, "consumer")


def new_request(api, owner, user):
    asset = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    url = "/api/apis/" + asset
    publish_asset(api, url, owner).raise_for_status()
    row = (
        api.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "版を跨ぐ利用申請"},
        )
        .raise_for_status()
        .json()
    )
    rule = {
        "asset_id": asset,
        "environment": "sandbox",
        "project": "finance",
        "threshold": 9,
        "minutes": 1,
        "stop": True,
    }
    api.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    return row, rule


def verify_approval(snapshot, identity, revision, history):
    rights = [r for r in snapshot.rows["access_rights"] if r["id"] == identity]
    assert len(rights) == 1 and rights[0]["status"] == "approved", "[rollback-grant]"
    right = rights[0]
    assert right["revision"] == right["approval_revision"] == revision + 1
    decisions = [
        r
        for r in snapshot.rows["audit_events"]
        if r["asset_id"] == right["asset_id"] and r["action"] == "approve"
    ]
    assert len(decisions) == history, "[rollback-approval-count]"
    assert (
        right["approval_basis"] == "manual"
        and right["approval_request_id"] == decisions[0]["request_id"]
    )
    return right


def try_candidate(db, old, new):
    """配備Lambdaの公開条件に合わない場合は、旧DBで権限付与・初期登録・API起動に進まない。"""
    previous = read(db)
    assert previous.version == [old]
    try:
        with db.connect() as conn:
            require_schema(conn, Config("packages/database/alembic.ini"))
    except RuntimeError as exc:
        assert old != new and "完了版" in str(exc)
        verify_state(read(db), previous, "新版と旧DBの不一致")
        return "配備拒否・書込みなし"
    assert old == new, "[incompatible-release]"
    with client(db, {}) as (api, owner, user):
        approved(api, owner, user, slug="candidate-old")
    assert len(read(db).rows["access_rights"]) == len(previous.rows["access_rights"]) + 1
    return "起動・書込み"


def exercise_pair(db, peer, trace):
    new, old = database_revision(ROOT), database_revision(peer["root"])
    with client(db, peer, upgrade=True) as (api, owner, user):
        approved(api, owner, user, slug="previous-old")
    assert len(read(db).rows["access_rights"]) == 1
    old_columns = schema(db)
    candidate_old = try_candidate(db, old, new)
    backup = Backup(db)
    with client(db, {}, upgrade=True) as (api, owner, user):
        with db.connect() as conn:
            require_schema(conn, Config("packages/database/alembic.ini"))
        check_compatibility(old_columns, schema(db))
        request, rule = new_request(api, owner, user)
        identity = request["id"]
        decision = {"action": "approve", "revision": request["revision"], "reason": "移行後の承認"}
        endpoint = "/api/requests/" + identity
    pending = read(db)
    assert pending.version == [new] and all(
        row in pending.rows["audit_events"] for row in backup.state.rows["audit_events"]
    )
    initial = next(r for r in pending.rows["access_rights"] if r["id"] == identity)
    assert initial["status"] == "pending" and initial["reason"] == "版を跨ぐ利用申請"
    alert = next(r for r in pending.rows["alert_rules"] if r["id"] == identity)
    assert alert["observation_generation"] and alert["threshold"] == 9
    new_fields = alert.keys() - old_columns["alert_rules"]["columns"].keys()
    if int(old) < 29:
        assert "observation_generation" in new_fields
    with client(db, peer) as (api, owner, _):
        if new_fields:
            # 古いアプリは世代の列を知らない。同行の閾値だけを更新しても新列の値を保持する。
            api.put("/api/alerts", headers=owner, json={**rule, "threshold": 10}).raise_for_status()
        ok = api.post(endpoint, headers=owner, json=decision)
        assert ok.status_code == 200, ok.text
        committed = read(db)
        retry = api.post(endpoint, headers=owner, json=decision)
        assert retry.status_code == 409, "[old-server-retry]"
        verify_state(read(db), committed, "旧版での承認再送")
    after_rule = next(r for r in committed.rows["alert_rules"] if r["id"] == identity)
    assert after_rule["threshold"] == (10 if new_fields else 9)
    assert after_rule["observation_generation"] == alert["observation_generation"], (
        "[rollback-new-field]"
    )
    assert all(after_rule[field] == alert[field] for field in new_fields)
    granted = verify_approval(committed, identity, request["revision"], trace[-1]["history"])
    assert all(r in committed.rows["audit_events"] for r in pending.rows["audit_events"])
    assert all(
        r in committed.rows["access_rights"]
        for r in pending.rows["access_rights"]
        if r["id"] != identity
    )
    with client(db, {}, upgrade=True) as (api, owner, user):
        verify_state(read(db), committed, "再配備での確定行")
        replay = api.post(endpoint, headers=owner, json=decision)
        assert replay.status_code == 409, "[redeploy-retry]"
        verify_state(read(db), committed, "新版での承認再送")
        approved(api, owner, user, slug="candidate-new")
    final = read(db)
    assert (
        final.version == [new]
        and len(final.rows["access_rights"]) == len(committed.rows["access_rights"]) + 1
    )
    assert verify_approval(final, identity, request["revision"], 1) == granted
    assert all(r in final.rows["audit_events"] for r in committed.rows["audit_events"])
    assert after_rule in final.rows["alert_rules"]
    # 別DBへの復元では復旧点以降の更新は失われる。旧アプリへの切り戻しとは独立に確認する。
    with backup.restore() as restored:
        verify_state(read(restored), backup.state, "移行前の退避復元")
        assert not any(r["id"] == identity for r in read(restored).rows["access_rights"])
        with client(restored, peer) as (api, owner, user):
            approved(api, owner, user, slug="restored-old")
        assert len(read(restored).rows["access_rights"]) == len(backup.state.rows["access_rights"]) + 1
    verify_state(read(db), final, "別領域への復元元")
    return {
        "old": old,
        "new": new,
        "matrix": {
            "old/old": "起動・書込み",
            "new/old": candidate_old,
            "old/new": "起動・書込み",
            "new/new": "起動・書込み",
        },
        "approval": [ok.status_code, retry.status_code, replay.status_code],
        "revision": [request["revision"], granted["revision"]],
        "newFields": sorted(new_fields),
        "approvedAudits": sum(
            r["action"] == "approve" and r["asset_id"] == rule["asset_id"]
            for r in final.rows["audit_events"]
        ),
        "preserved": ["申請", "利用権", "承認根拠", "監査", "観測世代"],
        "restored": backup.state.digest(),
        "restarted": final.digest(),
    }


def test_release_matrix(tmp_path, record_property):
    """公開先の実装・移行前後のDBを全組み合わせで起動または拒否し、再送でも新列と一度の承認を保つ。"""
    trace = states("releasepair.redeployTest")
    base = os.environ["RECOVERY_BASE_SHA"]
    deployment = json.loads(os.environ.get("RECOVERY_DEPLOYMENT", "null"))
    deployed = deployment["merge"] if deployment else base
    results = {}
    for name, tag in release_tags(deployed).items():
        db = sa.create_engine(f"sqlite:///{tmp_path / (name + '.sqlite')}")
        try:
            with released(tmp_path / name, tag) as (peer, sha):
                results[name] = {"tag": tag, "commit": sha, **exercise_pair(db, peer, trace)}
        finally:
            db.dispose()
    assert any(r["old"] != r["new"] for r in results.values())
    record_property(
        "release_pairs",
        json.dumps(
            {"base": git("rev-parse", base), "deployment": deployment, "results": results},
            ensure_ascii=False,
        ),
    )


def test_retirement_window(tmp_path, monkeypatch, record_property):
    """拡張・移送・照合・切替を経た旧列だけを廃止し、以後は別DBへの復元を経て旧アプリを再開する。"""
    import pytest
    from alembic import command

    from tests.recovery.releases import allow_retirement

    trace = states("releasepair.retirementTest")
    db = sa.create_engine(f"sqlite:///{tmp_path / 'column.db'}", isolation_level="AUTOCOMMIT")
    monkeypatch.setattr("tsugite_db.session.engine", lambda: db)
    config = Config("packages/database/alembic.ini")
    checkpoints = []

    def mark(database, phase, verified=False, saved=False):
        stage = trace[len(checkpoints) + 1]
        actual = schema(database)
        readable = "name" in actual["assets"]["columns"]
        assert (phase, verified, saved, readable) == (
            stage["phase"],
            stage["verified"],
            stage["saved"],
            stage["oldReadable"],
        )
        if readable:
            check_compatibility(initial, actual)
        else:
            with pytest.raises(ValueError, match="assets.name"):
                check_compatibility(initial, actual)
        checkpoints.append(
            {"phase": phase, "verified": verified, "saved": saved, "oldReadable": readable}
        )

    def equal(conn):
        return (
            conn.exec_driver_sql(
                "SELECT count(*) FROM assets WHERE new_name IS NULL OR name <> new_name"
            ).scalar_one()
            == 0
        )

    try:
        command.upgrade(config, "head")
        initial = schema(db)
        with db.connect() as conn:
            conn.exec_driver_sql(
                "INSERT INTO assets (id,owner,name,summary,spec,targets,published,revision) "
                "VALUES ('one','supply','同名','甲','{}','{}',0,1),('two','other','同名','乙','{}','{}',0,1)"
            )
            mark(db, 0)
            conn.exec_driver_sql("ALTER TABLE assets ADD COLUMN new_name VARCHAR(120)")
            mark(db, 1)
            conn.exec_driver_sql("UPDATE assets SET new_name=name WHERE id='one'")
            assert not equal(conn), "[partial-copy]"
            conn.exec_driver_sql("UPDATE assets SET new_name=name WHERE new_name IS NULL")
            mark(db, 2)
            assert equal(conn)
            mark(db, 3, True)
            # 読取切替の直前に旧版が確定した書込み。過去の照合結果を再利用しない。
            conn.exec_driver_sql("UPDATE assets SET name='更新済み', revision=2 WHERE id='two'")
            with pytest.raises(ValueError, match="全行照合"):
                allow_retirement(
                    reconciled=equal(conn), switched=True, rollback_open=False, verified_backup=True
                )
            conn.exec_driver_sql("UPDATE assets SET new_name=name WHERE new_name<>name")
            rows = list(conn.exec_driver_sql("SELECT id,new_name,revision FROM assets ORDER BY id"))
            assert rows == [("one", "同名", 1), ("two", "更新済み", 2)]
            backup = Backup(db)
            with backup.restore() as restored:
                verify_state(read(restored), backup.state, "廃止前の退避")
            mark(db, 4, True, True)
            with pytest.raises(ValueError, match="旧版の停止"):
                allow_retirement(
                    reconciled=equal(conn), switched=True, rollback_open=True, verified_backup=True
                )
            allow_retirement(
                reconciled=equal(conn), switched=True, rollback_open=False, verified_backup=True
            )
            conn.exec_driver_sql("ALTER TABLE assets DROP COLUMN name")
            mark(db, 5, True, True)
            with pytest.raises(RuntimeError, match="移行未完了の列"):
                require_schema(conn, config)
            assert (
                list(conn.exec_driver_sql("SELECT id,new_name,revision FROM assets ORDER BY id")) == rows
            )
        with backup.restore() as restored:
            verify_state(read(restored), backup.state, "旧版の読取再開")
            mark(restored, 4, True, True)
            with restored.connect() as conn:
                require_schema(conn, config)
                assert (
                    list(conn.exec_driver_sql("SELECT id,name,revision FROM assets ORDER BY id")) == rows
                )
                conn.exec_driver_sql(
                    "UPDATE assets SET summary='再開', revision=3 WHERE id='two' AND revision=2"
                )
                assert (
                    conn.exec_driver_sql("SELECT summary FROM assets WHERE id='two'").scalar_one()
                    == "再開"
                )
        assert len(checkpoints) == len(trace) - 1
        record_property("retirement", json.dumps(checkpoints))
    finally:
        db.dispose()
