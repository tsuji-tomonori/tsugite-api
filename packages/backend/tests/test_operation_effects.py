"""既存の受入例が通らない分岐で、実登録した操作の読取りと確定行を検査する。"""

import json
from time import time
from unittest.mock import Mock

import pytest
from app.apis.consumer import gateway
from app.core import credential_policy
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import Response
from tsugite_db.models import (
    Access,
    AlertRule,
    Asset,
    CredentialLease,
    CredentialRule,
    DirectoryTree,
    MemberProfile,
    Notice,
    PortalKey,
    ProviderInquiry,
    ScopedOperationRule,
    SpecRelease,
    UpstreamLimit,
)
from tsugite_db.session import engine

from packages.tools.operations import sync_member_emails
from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset


@pytest.mark.parametrize(
    "method",
    [
        pytest.param(
            "GET", id="get", marks=pytest.mark.case_detail("取得が上限に達したとき一件通知する")
        ),
        pytest.param(
            "POST", id="post", marks=pytest.mark.case_detail("登録が上限に達したとき一件通知する")
        ),
        pytest.param(
            "PUT", id="put", marks=pytest.mark.case_detail("置換が上限に達したとき一件通知する")
        ),
        pytest.param(
            "PATCH", id="patch", marks=pytest.mark.case_detail("部分変更が上限に達したとき一件通知する")
        ),
        pytest.param(
            "DELETE", id="delete", marks=pytest.mark.case_detail("削除が上限に達したとき一件通知する")
        ),
    ],
)
def test_method_quota_and_notice(portal, monkeypatch, method):
    """転送する各メソッドで利用枠を確保し、上限通知を一度だけ保存して超過時は転送しない。"""
    owner, user = (headers(portal, role) for role in ("provider", "consumer"))
    operation = FORM["spec"]["paths"]["/items"]["get"]
    spec = {**FORM["spec"], "paths": {"/items": {method.lower(): operation}}}
    asset = (
        portal.post("/api/apis", headers=owner, json={**FORM, "spec": spec})
        .raise_for_status()
        .json()["id"]
    )
    url = "/api/apis/" + asset
    publish_asset(portal, url, owner).raise_for_status()
    form = {"project": "finance", "environment": "sandbox", "reason": "環境別の利用枠"}
    grant = portal.post(url + "/requests", headers=user, json=form).raise_for_status().json()
    portal.post(
        "/api/requests/" + grant["id"],
        headers=owner,
        json={"action": "approve", "revision": grant["revision"], "reason": "確認"},
    ).raise_for_status()
    token = invocation_headers(portal, user)
    portal.put(
        url + "/traffic-limits/sandbox", headers=owner, json={"rate": 1, "burst": 5}
    ).raise_for_status()
    rule = {
        "asset_id": asset,
        "environment": "sandbox",
        "project": "finance",
        "threshold": 1,
        "minutes": 1,
        "stop": True,
    }
    portal.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    dispatch = Mock(return_value=Response(status_code=200))
    monkeypatch.setattr(gateway, "dispatch", dispatch)
    monkeypatch.setattr("app.apis.organization.alerts.time", lambda: 120)
    path = f"/api/invoke/{asset}/sandbox/finance/items"
    for expected in (200, 429):
        assert portal.request(method, path, headers=token).status_code == expected
        with Session(engine()) as db:
            assert db.get_one(AlertRule, grant["id"]).calls == 1
            assert db.get_one(UpstreamLimit, (asset, "sandbox")).scheduled_us > 0
            assert len(list(db.scalars(select(Notice).where(Notice.asset_id == asset)))) == 1
        assert dispatch.call_count == 1


def test_lease_slots_are_independent(portal, monkeypatch):
    """二つの認証情報のうち本人が選んだ利用枠だけが更新開始時刻に新しい版に移る。"""
    user = headers(portal, "consumer")
    asset, _, _ = approved(portal, headers(portal, "provider"), user)
    now = int(time())
    monkeypatch.setattr(credential_policy, "clock", lambda: now)
    data = {
        "mode": "app",
        "kind": "personal",
        "name": "本人用",
        "project": "finance",
        "ttl_minutes": 10,
        "refresh_minutes": 1,
        "api_ids": [asset],
        "environments": {asset: "sandbox"},
    }
    key = portal.post("/api/credentials", headers=user, json=data).raise_for_status().json()["id"]
    portal.post(
        "/api/credentials", headers=user, json={**data, "mode": "bearer", "name": "もう一つの本人用"}
    ).raise_for_status()
    url = "/api/credentials/" + key + "/token"
    form = {
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
        "subject_token": user["Authorization"].removeprefix("Bearer "),
    }
    portal.post(url, headers=user).raise_for_status()
    first = portal.post(url + "-exchange", data=form).raise_for_status().json()
    now += 59
    assert (
        portal.post(url + "-exchange", data=form).raise_for_status().json()["access_token"]
        == first["access_token"]
    )
    now += 1
    assert (
        portal.post(url + "-exchange", data=form).raise_for_status().json()["access_token"]
        != first["access_token"]
    )
    with Session(engine()) as db:
        assert sorted(
            (lease.issued, lease.revision) for lease in db.scalars(select(CredentialLease))
        ) == [(now - 60, 1), (now, 2)]


def test_admin_removal_preserves_other_memberships(portal):
    """引継ぎ済みの管理者を削除しても残る管理者と所属を維持し、再度の削除で名簿を進めない。"""
    admin = headers(portal, "admin")
    original = portal.get("/api/me", headers=admin).raise_for_status().json()
    person = (
        portal.post(
            "/api/members",
            headers=admin,
            json={"email": "delegate@example.test", "full_name": "引継 太郎", "project": "supply"},
        )
        .raise_for_status()
        .json()
    )
    url = "/api/members/" + person["subject"]
    portal.put(url + "/admin-role", headers=admin, json={"admin": True}).raise_for_status()
    for _ in range(2):
        portal.delete(url, headers=admin).raise_for_status()
        me = portal.get("/api/me", headers=admin).raise_for_status().json()
        assert me["admin"] and me["projects"] == original["projects"]
        with Session(engine()) as db:
            roster = db.get_one(DirectoryTree, "admin_roles")
            assert (json.loads(roster.units), roster.revision) == (["admin"], 2)


def test_unit_stop_and_transfer_references(portal):
    """初回停止は名簿を初期化し、組織移管は提供者・審査先・認証情報と担当解除だけを反映する。"""
    admin = headers(portal, "admin")
    prefix = "/api/workspace/units/"
    portal.put(
        prefix + "finance/state", headers=admin, json={"stopped": True, "stop_reason": "一時停止"}
    ).raise_for_status()
    for unit in ("former", "next"):
        portal.put(
            prefix + unit, headers=admin, json={"kind": "project", "name": unit}
        ).raise_for_status()
    owner = headers(portal, "provider")
    item = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    key = item["id"]
    with Session(engine()) as db, db.begin():
        db.get_one(Asset, key).owner = "former"
        db.add(
            PortalKey(
                id="active",
                project="former",
                creator="provider",
                name="有効",
                kind="personal",
                digest="sample",
                scopes="[]",
            )
        )
        db.add(
            ProviderInquiry(
                id="test",
                requester="consumer",
                asset_id=key,
                owner="former",
                asset_name="在庫",
                title="質問",
                question="時刻",
                assignee="provider",
            )
        )
        db.add(
            Access(
                id=key + "/outside/sandbox",
                project="outside",
                asset_id=key,
                environment="sandbox",
                status="pending",
                reason="検証",
                stage="unit/former",
                submission=json.dumps({"steps": ["unit/former"], "departments": ["former"]}),
            )
        )
    portal.post(
        prefix + "former/transfer", headers=admin, json={"destination": "next"}
    ).raise_for_status()
    with Session(engine()) as db:
        assert db.get_one(Asset, key).owner == db.get_one(PortalKey, "active").project == "next"
        assert db.get_one(Access, key + "/outside/sandbox").stage == "unit/next"
        assert db.get_one(ProviderInquiry, "test").assignee is None


def test_delete_unit_restores_legacy_policy(portal):
    """組織廃止で最後の追加制限を除き、保管していた従来の制限を本人ごとに復元する。"""
    admin = headers(portal, "admin")
    url = "/api/workspace/units/closed"
    portal.put(url, headers=admin, json={"name": "廃止対象", "kind": "project"}).raise_for_status()
    with Session(engine()) as db, db.begin():
        for name in ("one", "two"):
            db.add(
                ScopedOperationRule(
                    asset_id="item", environment="sandbox", project="closed", subject=name, ops="[]"
                )
            )
            db.add(CredentialRule(id="person-shadow/item/" + name, ops='["GET /items"]'))
        db.add(CredentialRule(id="person/item/one", ops="[]"))
    portal.delete(url, headers=admin).raise_for_status()
    with Session(engine()) as db:
        assert list(db.scalars(select(ScopedOperationRule))) == []
        assert sorted((r.id, r.ops) for r in db.scalars(select(CredentialRule))) == [
            ("person/item/one", '["GET /items"]'),
            ("person/item/two", '["GET /items"]'),
        ]


def test_edit_retains_unrecorded_legacy_release(portal):
    """版履歴のない公開済み商品の提供内容を変える前に、直前の公開版だけを保存する。"""
    owner = headers(portal, "provider")
    item = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    with Session(engine()) as db, db.begin():
        db.get_one(Asset, item["id"]).published = True
    url = "/api/apis/" + item["id"]
    revision = portal.get(url, headers=owner).raise_for_status().json()["revision"]
    portal.put(
        url,
        headers=owner,
        params={"revision": revision},
        json={**FORM, "release_note": "旧版からの変更"},
    ).raise_for_status()
    with Session(engine()) as db:
        assert [(r.asset_id, r.number) for r in db.scalars(select(SpecRelease))] == [(item["id"], 1)]


def test_directory_sync_commits_only_verified_changes(portal):
    """名簿同期は確認した本人の行だけを作成・更新し、確認できない変更を保存しない。"""
    from packages.tools.tests.test_sync_member_emails import record

    idp = Mock()
    for email, subject, count in [
        ("first@example.test", "one", 1),
        ("next@example.test", "one", 1),
        ("wrong@example.test", "two", 0),
    ]:
        idp.get_paginator("list_users").paginate.return_value = [{"Users": [record("one", email)]}]
        idp.admin_get_user.return_value = record(subject, email, listed=False)
        assert sync_member_emails.sync(idp, engine(), "pool", apply=True)["changed"] == count
    with Session(engine()) as db:
        assert [(p.subject, p.email) for p in db.scalars(select(MemberProfile))] == [
            ("one", "next@example.test")
        ]


def test_authorizer_and_department_snapshot(portal, monkeypatch):
    """実際の認証情報で許可された呼出を、実行時の部署と対象環境だけの月次集計に含める。"""
    from datetime import UTC, datetime

    from api_auth import authorizer

    admin, user, owner = (headers(portal, role) for role in ("admin", "consumer", "provider"))
    for unit, kind, parent in (("branch", "department", ""), ("finance", "project", "branch")):
        portal.put(
            "/api/workspace/units/" + unit,
            headers=admin,
            json={"name": unit, "parent": parent, "kind": kind},
        ).raise_for_status()
    asset, _, path = approved(portal, owner, user)
    assert portal.get(
        f"/api/credential-limits/apis/{asset}", headers=owner
    ).raise_for_status().json() == {"inherited_minutes": 60, "max_minutes": None}
    token = invocation_headers(portal, user)
    monkeypatch.setenv("ORIGIN_SECRET", "local-check")
    result = authorizer.handler(
        {
            "headers": {"authorization": token["Authorization"], "x-tsugite-origin": "local-check"},
            "rawPath": path,
            "requestContext": {"requestId": "local-auth-check", "http": {"method": "GET"}},
        },
        None,
    )
    assert result["isAuthorized"]
    monkeypatch.delenv("ORIGIN_SECRET")
    portal.get(path, headers=token).raise_for_status()
    for env, expected in (("sandbox", 1), ("production", 0)):
        params = {"unit": "branch", "month": datetime.now(UTC).strftime("%Y-%m"), "environment": env}
        counts = (
            portal.get("/api/metrics/monthly", headers=admin, params=params).raise_for_status().json()
        )
        assert counts["calls"] == expected and (counts["p95_ms"] is not None) == bool(expected), (
            "[monthly-environment]"
        )


def test_requests_match_visible_rows_and_columns(portal):
    """同一商品の別環境、別版、別人と別プロジェクトを混在させ、申請の過不足と開示列を照合する。"""
    from collections import Counter

    owner, user = (headers(portal, who) for who in ("provider", "consumer"))
    first, _, _ = approved(portal, owner, user)
    other = (
        portal.post(
            "/api/apis",
            headers=owner,
            json={**FORM, "name": "別版", "slug": "another-version", "version_of": first},
        )
        .raise_for_status()
        .json()["id"]
    )
    # 一覧の期待値を可視性の実装から作らず、公開する申請を入力例で指定する。
    examples = [
        ("another-env", first, "finance", "production", None, True),
        ("my-personal", first, "finance", "sandbox", "consumer", True),
        ("other-person", first, "finance", "sandbox", "provider", False),
        ("unrelated", first, "other", "sandbox", None, False),
        ("other-version", other, "finance", "sandbox", None, True),
    ]
    with Session(engine()) as db, db.begin():
        for identity, asset, project, env, subject, _ in examples:
            db.add(
                Access(
                    id=identity,
                    asset_id=asset,
                    project=project,
                    environment=env,
                    subject=subject,
                    applicant=subject or "consumer",
                    reason=identity,
                    status="pending",
                )
            )
    public = set(
        "id asset_id asset_name project environment reason subject applicant decision_reason application stage status revision tasks reviewable".split()
    )
    for view in ("", first, other):
        response = portal.get(
            "/api/requests", headers=user, params={"asset_id": view}
        ).raise_for_status()
        rows = response.json()
        expected = Counter(
            identity
            for identity, asset, _, _, _, visible in examples
            if visible and (not view or view == asset)
        )
        if not view or view == first:
            expected[first + "/finance/sandbox"] += 1
        assert Counter(row["id"] for row in rows) == expected, "[request-visible-multiset]"
        assert all(set(row) == public for row in rows), "[request-visible-columns]"
        for row in rows:
            assert row["asset_name"] == ("別版" if row["asset_id"] == other else FORM["name"]), (
                "[request-asset-join]"
            )
