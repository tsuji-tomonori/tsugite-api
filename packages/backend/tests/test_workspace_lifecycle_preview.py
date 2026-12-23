"""管理者の組織移管・廃止プレビューは、対象の実記録を一切書き換えずに集計する。"""

import json
import sqlite3

from app.core.catalog import right_id
from sqlalchemy.orm import Session
from tsugite_db.models import (
    Access,
    AlertRule,
    Asset,
    CredentialRule,
    DirectoryTree,
    PortalKey,
    ScopedOperationRule,
)
from tsugite_db.session import engine

from tests.support.catalog import headers


def add_unit(portal, admin, key, kind="project", **parent):
    result = portal.put(
        f"/api/workspace/units/{key}", headers=admin, json={"name": key, "kind": kind, **parent}
    )
    assert result.status_code == 200


def snapshot(path):
    with sqlite3.connect(path) as db:
        return tuple(db.iterdump())


def seed_dependencies():
    routed = json.dumps({"steps": ["unit/finance"], "departments": ["finance"]})
    asset = "synthetic-api-record"
    with Session(engine()) as db:
        db.add_all(
            [
                Asset(
                    id=asset,
                    owner="finance",
                    name="合成商品",
                    summary="合成の説明",
                    spec="{}",
                    targets="{}",
                    policy=json.dumps({"projects": ["finance"], "delegates": ["finance"]}),
                    offers=json.dumps({"sandbox": {"steps": ["unit/finance"]}}),
                    publication_request=routed,
                ),
                DirectoryTree(id="publication", units=routed),
                Access(
                    id=right_id(asset, "finance", "sandbox"),
                    asset_id=asset,
                    project="finance",
                    environment="sandbox",
                    reason="合成申請",
                    status="pending",
                    submission=routed,
                ),
                Access(
                    id=right_id(asset, "finance", "production"),
                    asset_id=asset,
                    project="finance",
                    environment="production",
                    reason="合成承認済",
                    status="approved",
                ),
                Access(
                    id=right_id(asset, "finance", "staging"),
                    asset_id=asset,
                    project="finance",
                    environment="staging",
                    reason="対象外の取消済み",
                    status="revoked",
                ),
                AlertRule(
                    id=right_id(asset, "finance", "sandbox"),
                    asset_id=asset,
                    project="finance",
                    environment="sandbox",
                    threshold=10,
                    minutes=60,
                    stop=False,
                    enabled=True,
                ),
                PortalKey(
                    digest="non-credential-test-value",
                    name="合成認証情報",
                    project="finance",
                    creator="consumer",
                    kind="personal",
                    scopes="[]",
                ),
                PortalKey(
                    digest="retired-test-value",
                    name="対象外の失効済み",
                    project="finance",
                    creator="consumer",
                    kind="personal",
                    scopes="[]",
                    revoked=True,
                ),
                CredentialRule(id="unit/finance", limit_minutes=7),
                CredentialRule(id="unit/next-project", limit_minutes=8),
            ]
        )
        db.commit()


def test_workspace_lifecycle_preview_http(portal, tmp_path):
    """200/403/404を照合し、対象・競合・全影響・既存の確定処理の再判定を実HTTPで確認する。"""
    admin, reader = [headers(portal, role) for role in ("admin", "consumer")]
    add_unit(portal, admin, "next-project")
    add_unit(portal, admin, "team-parent", "department")
    add_unit(portal, admin, "team-child", "department", parent="team-parent")
    source = "/api/workspace/units/finance"
    route = source + "/lifecycle-preview"
    assert (
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": "consumer", "unit_id": "next-project", "leader": True},
        ).status_code
        == 200
    )
    seed_dependencies()
    prior = snapshot(tmp_path / "catalog.db")

    assert portal.get(route, headers=reader).status_code == 403
    assert portal.get("/api/workspace/units/absent/lifecycle-preview", headers=admin).status_code == 404

    delete = portal.get(route, headers=admin)
    assert delete.status_code == 200
    assert delete.json()["source"] == "finance" and delete.json()["destination"] is None
    assert delete.headers["cache-control"] == "no-store"
    assert delete.json()["source_member_count"] == 1
    assert delete.json()["destination_member_count"] is None
    impacts = delete.json()["impacts"]
    assert impacts == {
        "memberships": 1,
        "child_units": 0,
        "products": 1,
        "review_routes": 4,
        "pending_requests": 1,
        "approved_grants": 1,
        "credentials": 1,
        "connection_settings": 1,
        "monitoring_rules": 1,
        "credential_limits": 1,
    }
    blockers = delete.json()["blockers"]
    assert len(blockers) >= 7 and any("接続設定" in text for text in blockers)

    incompatible = portal.get(route, headers=admin, params={"destination": "team-parent"}).json()
    assert incompatible["impacts"] is None
    assert incompatible["blockers"] == ["同じ種類の移管先を選んでください"]
    descendants = portal.get("/api/workspace/units/team-parent/lifecycle-preview", headers=admin).json()
    assert descendants["impacts"]["child_units"] == 1
    assert descendants["blockers"] == ["配下の部署・プロジェクトがあります。移管先を選択してください"]
    transfer = portal.get(route, headers=admin, params={"destination": "next-project"})
    assert transfer.status_code == 200
    assert transfer.json()["destination"] == "next-project"
    assert transfer.json()["source_member_count"] == 1
    assert transfer.json()["destination_member_count"] == 1
    assert {k: v for k, v in transfer.json()["impacts"].items() if k != "memberships"} == {
        k: v for k, v in impacts.items() if k != "memberships"
    }
    assert "移管先に同じ設定があります。重複を解消してください" in transfer.json()["blockers"]
    assert snapshot(tmp_path / "catalog.db") == prior
    rejected = portal.post(source + "/transfer", headers=admin, json={"destination": "next-project"})
    assert rejected.status_code == 409
    assert rejected.json()["detail"] in transfer.json()["blockers"]
    assert snapshot(tmp_path / "catalog.db") == prior


def test_workspace_lifecycle_preview_stopped_ancestor(portal, tmp_path):
    """確定前の読取が未停止でも、後から先祖が停止した場合は確定側の再判定を優先する。"""
    admin = headers(portal, "admin")
    add_unit(portal, admin, "move-origin")
    add_unit(portal, admin, "stop-parent", "department")
    add_unit(portal, admin, "move-target", parent="stop-parent")
    url = "/api/workspace/units/move-origin"
    params = {"destination": "move-target"}
    route = url + "/lifecycle-preview"
    assert portal.get(route, headers=admin, params=params).json()["blockers"] == []
    stopped = portal.put("/api/workspace/units/stop-parent/state", headers=admin, json={"stopped": True})
    assert stopped.status_code == 200
    unchanged = snapshot(tmp_path / "catalog.db")
    denied = portal.post(url + "/transfer", headers=admin, json=params)
    assert denied.status_code == 409
    preview = portal.get(route, headers=admin, params=params).json()
    assert preview["impacts"]["memberships"] == 0
    assert preview["blockers"] == [denied.json()["detail"]]
    assert snapshot(tmp_path / "catalog.db") == unchanged


def test_workspace_lifecycle_preview_scoped_rule_collision(portal, tmp_path):
    """範囲別ルールは同じ商品・環境・本人の重複だけを拒否し、事前確認と失敗で記録を変えない。"""
    admin, reader = [headers(portal, role) for role in ("admin", "consumer")]
    for key in ("scope-origin", "scope-next"):
        add_unit(portal, admin, key)
    source, target = "scope-origin", "scope-next"
    asset, subject = "synthetic-rule-product", "consumer"
    origin = (asset, "sandbox", source, subject)
    duplicate = (asset, "sandbox", target, subject)
    unrelated = (asset, "production", target, subject)
    path = "/api/workspace/units/" + source
    query = {"destination": target}

    def rule(identity, ops):
        return ScopedOperationRule(
            asset_id=identity[0],
            environment=identity[1],
            project=identity[2],
            subject=identity[3],
            ops=json.dumps(ops),
        )

    with Session(engine()) as db:
        db.add(
            Asset(
                id=asset,
                owner="supply",
                name="範囲別操作の対象商品",
                summary="合成商品",
                spec="{}",
                targets="{}",
            )
        )
        db.add_all([rule(origin, ["GET /items"]), rule(unrelated, [])])
        db.commit()
    before = snapshot(tmp_path / "catalog.db")
    assert portal.get(path + "/lifecycle-preview", headers=reader, params=query).status_code == 403
    valid = (
        portal.get(path + "/lifecycle-preview", headers=admin, params=query).raise_for_status().json()
    )
    assert valid["destination"] == target and valid["blockers"] == []
    assert snapshot(tmp_path / "catalog.db") == before
    with Session(engine()) as db:
        db.add(rule(duplicate, ["GET /health"]))
        db.commit()
    before_conflict = snapshot(tmp_path / "catalog.db")
    blocked = (
        portal.get(path + "/lifecycle-preview", headers=admin, params=query).raise_for_status().json()
    )
    assert blocked["blockers"] == ["移管先に同じ設定があります。重複を解消してください"]
    assert snapshot(tmp_path / "catalog.db") == before_conflict
    denied = portal.post(path + "/transfer", headers=admin, json=query)
    assert denied.status_code == 409 and denied.json()["detail"] in blocked["blockers"]
    assert snapshot(tmp_path / "catalog.db") == before_conflict
    with Session(engine()) as db:
        db.delete(db.get(ScopedOperationRule, duplicate))
        db.commit()
    portal.post(path + "/transfer", headers=admin, json=query).raise_for_status()
    with Session(engine()) as db:
        assert db.get(ScopedOperationRule, origin) is None
        assert json.loads(db.get(ScopedOperationRule, duplicate).ops) == ["GET /items"]
        assert json.loads(db.get(ScopedOperationRule, unrelated).ops) == []
