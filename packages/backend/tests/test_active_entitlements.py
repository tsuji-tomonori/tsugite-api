"""選んだ所属内の有効な利用権を読み取り専用で数える条件を確かめる。"""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.apis.consumer import dashboard, gateway
from app.core import version_lifecycle
from app.core.auth import DEMO_GROUPS
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from tsugite_db.models import Access, AccessLog, Asset
from tsugite_db.session import engine

from tests.support.catalog import FORM, SPEC, headers, publish_asset

COUNT = "/api/dashboard/active-entitlements"


def publish(portal, owner, slug, **form):
    url = (
        "/api/apis/"
        + (
            portal.post("/api/apis", headers=owner, json={**FORM, "slug": slug, **form})
            .raise_for_status()
            .json()["id"]
        )
    )
    publish_asset(portal, url, owner).raise_for_status()
    return url


def request_access(portal, reader, owner, url, project="finance", env="sandbox", personal=False):
    row = (
        portal.post(
            url + "/requests",
            headers=reader,
            json={
                "project": project,
                "environment": env,
                "personal": personal,
                "reason": "合成の棚卸し",
            },
        )
        .raise_for_status()
        .json()
    )
    decision = "/api/requests/" + row["id"]
    if row["status"] == "pending":
        row = (
            portal.post(
                decision,
                headers=owner,
                json={"action": "approve", "reason": "確認", "revision": row["revision"]},
            )
            .raise_for_status()
            .json()
        )
    assert row["status"] == "approved"
    return decision, row


def test_active_entitlements_follow_current_project_and_person(portal, monkeypatch):
    """本人・共有の重複を除き、兼務先・他人・個人専用の利用権を混ぜず、所属解除後は参照しない。"""
    monkeypatch.setitem(DEMO_GROUPS, "entitlement-peer", ["use-finance"])
    reader, owner, admin, peer = (
        headers(portal, role) for role in ("consumer", "provider", "admin", "entitlement-peer")
    )
    for key in ("freight", "empty"):
        portal.put(
            "/api/workspace/units/" + key, headers=admin, json={"name": key, "kind": "project"}
        ).raise_for_status()
        portal.put(
            "/api/workspace/memberships", headers=admin, json={"unit_id": key, "subject": "consumer"}
        ).raise_for_status()
    sample = publish(portal, owner, "confirmed-asset")
    other = publish(portal, owner, "other-person-asset")
    private = portal.get("/api/me", headers=reader).raise_for_status().json()["personal_project"]
    request_access(portal, reader, owner, sample)
    request_access(portal, reader, owner, sample, personal=True)
    request_access(portal, reader, owner, sample, env="production")
    request_access(portal, reader, owner, other, project="freight")
    request_access(portal, peer, owner, other, personal=True)
    request_access(portal, reader, owner, other, env="production", personal=True)
    request_access(portal, reader, owner, other, project=private, personal=True)
    fixed = datetime(2026, 12, 20, 4, 30, tzinfo=UTC)
    monkeypatch.setattr(dashboard, "now", lambda: fixed)

    def read(project):
        return portal.get(COUNT, headers=reader, params={"project": project})

    with Session(engine()) as db:
        before = db.execute(select(Access.id, Access.status, Access.revision).order_by(Access.id)).all()
        log_count = db.scalar(select(func.count()).select_from(AccessLog))
    for project, count, products in (("finance", 3, 2), ("freight", 1, 1), ("empty", 0, 0)):
        payload = read(project).raise_for_status().json()
        assert payload == {
            "active_count": count,
            "active_product_count": products,
            "as_of": "2026-12-20T04:30:00Z",
        }, "[entitlement-deduplicates-scope]"
    with Session(engine()) as db:
        assert (
            db.execute(select(Access.id, Access.status, Access.revision).order_by(Access.id)).all()
            == before
        )
        assert db.scalar(select(func.count()).select_from(AccessLog)) == log_count

    # 現在所属の公開一覧と、実際に集計できる本人所属は別。
    assert read(private).status_code == 403
    portal.delete(
        "/api/workspace/memberships", headers=admin, params={"subject": "consumer", "unit_id": "freight"}
    ).raise_for_status()
    assert read("freight").status_code == 403
    assert read("finance").raise_for_status().json()["active_count"] == 3


def test_active_entitlements_follow_effective_lifecycle(portal, monkeypatch):
    """掲載取り下げでは維持し、版期限・商品と親部署の停止・操作制限・利用権取消を件数に反映する。"""
    reader, owner, admin = (headers(portal, role) for role in ("consumer", "provider", "admin"))
    portal.put(
        "/api/workspace/metadata/department",
        headers=admin,
        json={"label": "部署", "public_values": False},
    ).raise_for_status()
    portal.put(
        "/api/workspace/units/parent",
        headers=admin,
        json={"name": "非公開の親部署", "kind": "department"},
    ).raise_for_status()
    portal.put(
        "/api/workspace/units/finance",
        headers=admin,
        json={"name": "会計", "kind": "project", "parent": "parent"},
    ).raise_for_status()
    assert "parent" not in {
        item["id"]
        for item in portal.get("/api/workspace", headers=reader).raise_for_status().json()["units"]
    }

    old = publish(portal, owner, "entitlement-old")
    new = publish(
        portal,
        owner,
        "entitlement-new",
        version_of=old.split("/")[-1],
        name="棚卸の新版",
        spec={**SPEC, "info": {**SPEC["info"], "version": "2.0"}},
    )
    old_approval, old_right = request_access(portal, reader, owner, old)
    request_access(portal, reader, owner, old, env="production")
    request_access(portal, reader, owner, new)
    deadline = datetime.now(UTC).replace(microsecond=0) + timedelta(days=1)
    rev = portal.get(old, headers=owner).raise_for_status().json()["revision"]
    portal.put(
        old + "/version-retirement/sandbox",
        headers=owner,
        json={"successor": "entitlement-new", "revision": rev, "ends_at": deadline.isoformat()},
    ).raise_for_status()
    instant = deadline - timedelta(microseconds=1)
    monkeypatch.setattr(dashboard, "now", lambda: instant)

    def never_forward(*args, **kwargs):
        raise AssertionError("読み取り集計は上流の操作を呼び出さない")

    monkeypatch.setattr(gateway, "dispatch", never_forward)

    def count():
        measured = (
            portal.get(COUNT, headers=reader, params={"project": "finance"}).raise_for_status().json()
        )
        assert set(measured) == {"active_count", "active_product_count", "as_of"}
        assert measured["active_product_count"] == int(measured["active_count"] > 0)
        assert datetime.fromisoformat(measured["as_of"]) == instant
        return measured["active_count"]

    assert count() == 3
    portal.put(old + "/publication", headers=owner, params={"published": False}).raise_for_status()
    assert count() == 3
    instant = deadline
    assert count() == 2, "[entitlement-expiry-boundary]"
    portal.put(new + "/suspension", headers=admin, params={"suspended": True}).raise_for_status()
    assert count() == 1
    portal.put(new + "/suspension", headers=admin, params={"suspended": False}).raise_for_status()
    portal.put(
        "/api/workspace/units/parent/state", headers=admin, json={"stopped": True}
    ).raise_for_status()
    assert count() == 0
    portal.put(
        "/api/workspace/units/parent/state", headers=admin, json={"stopped": False}
    ).raise_for_status()
    for permitted, expected in (([], 1), (["GET /items"], 2), (None, 2)):
        portal.put(
            new + "/operation-policy",
            headers=owner,
            json={"subject": "consumer", "operations": permitted},
        ).raise_for_status()
        assert count() == expected
    for policy, expected in (
        ({"visibility": "restricted", "projects": ["supply"]}, 1),
        ({"visibility": "all"}, 2),
    ):
        revision = portal.get(new, headers=owner).raise_for_status().json()["revision"]
        portal.put(
            new + "/policy", headers=owner, params={"revision": revision}, json=policy
        ).raise_for_status()
        assert count() == expected
    instant = deadline - timedelta(microseconds=1)
    portal.post(
        old_approval,
        headers=owner,
        json={"action": "revoke", "revision": old_right["revision"], "reason": "終了"},
    ).raise_for_status()
    assert count() == 2


def test_active_entitlements_ignores_unsupported_legacy_environment(portal):
    """過去の記録に残った未対応環境は、現在の環境別利用権に数えない。"""
    reader, owner = (headers(portal, role) for role in ("consumer", "provider"))
    product = publish(portal, owner, "current-environment")
    request_access(portal, reader, owner, product)
    asset_id = product.split("/")[-1]
    with Session(engine()) as db:
        asset = db.get(Asset, asset_id)
        targets = json.loads(asset.targets)
        targets["archived"] = "https://example.org/api"
        asset.targets = json.dumps(targets)
        db.add(
            Access(
                id=f"{asset_id}/finance/archived",
                asset_id=asset_id,
                project="finance",
                environment="archived",
                reason="旧データの照合",
                status="approved",
            )
        )
        db.commit()
    assert (
        portal.get(COUNT, headers=reader, params={"project": "finance"})
        .raise_for_status()
        .json()["active_count"]
        == 1
    )


def test_snapshot_expiry_matches_gateway_at_inclusive_boundary(monkeypatch):
    """集計時点と実行時点が同じなら、期限境界の判断も一致する。"""
    deadline = datetime(2026, 12, 20, 4, 30, tzinfo=UTC)
    asset = SimpleNamespace(retirements=json.dumps({"sandbox": {"ends_at": deadline.isoformat()}}))
    for offset, expected in ((-1, False), (0, True), (1, True)):
        instant = deadline + timedelta(microseconds=offset)
        monkeypatch.setattr(version_lifecycle, "now", lambda instant=instant: instant)
        assert version_lifecycle.expired(asset, "sandbox") is expected
        assert version_lifecycle.expired_at_snapshot(asset, "sandbox", at=instant) is expected
        assert version_lifecycle.expired(asset, "production") is False
        assert version_lifecycle.expired_at_snapshot(asset, "production", at=instant) is False


def test_active_entitlements_intersects_scoped_operations_without_mixing_environments(portal):
    """本人の操作を除いた環境だけを集計から外し、別環境と商品はそのまま残す。"""
    owner, consumer = (headers(portal, role) for role in ("provider", "consumer"))
    product = publish(portal, owner, "scoped-availability")
    request_access(portal, consumer, owner, product, env="sandbox")
    request_access(portal, consumer, owner, product, env="production")
    rule = {"subject": "consumer", "environment": "sandbox", "project": "finance"}

    def count():
        result = (
            portal.get(COUNT, headers=consumer, params={"project": "finance"}).raise_for_status().json()
        )
        return result["active_count"], result["active_product_count"]

    assert count() == (2, 1)
    portal.put(
        product + "/operation-policy", headers=owner, json={**rule, "operations": []}
    ).raise_for_status()
    assert count() == (1, 1)
    portal.put(
        product + "/operation-policy", headers=owner, json={**rule, "operations": None}
    ).raise_for_status()
    assert count() == (2, 1)
