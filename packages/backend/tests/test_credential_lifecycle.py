"""提供者・部署・プロジェクトの上限、更新と失効の秒境界、発行後の上限短縮を確認する。"""

import json
import re
from time import time

import pytest
from app.core import credential_policy
from sqlalchemy import select
from sqlalchemy.orm import Session
from tsugite_db.models import CredentialLease, PortalKey
from tsugite_db.session import engine

from tests.support.catalog import FORM, approved, headers, publish_asset
from tests.support.table_invariants import check_lease


def bearer(token):
    return {"Authorization": "Bearer " + token}


def test_nested_token_lifetime(portal, monkeypatch):
    """提供者・部署・プロジェクトの上限、更新と失効の秒境界、発行後の上限短縮を確認する"""
    owner, user, admin = (headers(portal, role) for role in ("provider", "consumer", "admin"))
    asset, _, path = approved(portal, owner, user)
    now = int(time())
    delta = 0
    monkeypatch.setattr(credential_policy, "clock", lambda: now + delta)
    for name, kind, parent in (
        ("org", "department", ""),
        ("team", "department", "org"),
        ("finance", "project", "team"),
    ):
        portal.put(
            "/api/workspace/units/" + name,
            headers=admin,
            json={"kind": kind, "name": name, "parent": parent},
        ).raise_for_status()

    def limit(resource, value, actor):
        return portal.put(
            "/api/credential-limits/" + resource, headers=actor, json={"max_minutes": value}
        )

    limit("apis/" + asset, 45, owner).raise_for_status()
    for name, inherited, chosen in (("org", 45, 30), ("team", 30, 25), ("finance", 25, 20)):
        assert limit("units/" + name, inherited + 1, admin).status_code == 422
        assert (
            limit("units/" + name, chosen, admin).raise_for_status().json()["inherited_minutes"]
            == inherited
        )
    assert limit("units/finance", 12, user).status_code == 403
    data = {
        "name": "短期",
        "mode": "bearer",
        "kind": "personal",
        "project": "finance",
        "api_ids": [asset],
    }
    assert (
        portal.post("/api/credentials", headers=user, json={**data, "ttl_minutes": 21}).status_code
        == 422
    )
    first = (
        portal.post(
            "/api/credentials", headers=user, json={**data, "ttl_minutes": 10, "refresh_minutes": 5}
        )
        .raise_for_status()
        .json()
    )
    with engine().connect() as connection:
        lease = connection.execute(select(CredentialLease.__table__)).mappings().one()
        check_lease(lease)
    endpoint = "/api/credentials/" + first["id"] + "/token"
    original = bearer(first["access_token"])
    assert portal.get(path, headers=original).is_success
    assert portal.post(endpoint, headers=original).status_code == 401
    assert portal.get(path, headers={**user, "X-Tsugite-Key-Id": first["id"]}).status_code == 401
    delta = 299
    before = portal.post(endpoint, headers=user).raise_for_status().json()
    assert before["access_token"] == first["access_token"] and before["refresh_after"] == 1
    delta = 300
    second = portal.post(endpoint, headers=user).raise_for_status().json()
    assert second["access_token"] != first["access_token"] and second["expires_in"] == 600
    delta = 599
    assert portal.get(path, headers=original).is_success
    delta = 600
    assert portal.get(path, headers=original).status_code == 401
    assert portal.get(path, headers=bearer(second["access_token"])).is_success
    limit("apis/" + asset, 2, owner).raise_for_status()
    assert portal.get(path, headers=bearer(second["access_token"])).status_code == 401
    short = portal.post(endpoint, headers=user).raise_for_status().json()
    assert short["expires_in"] == 120 and short["refresh_after"] == 120
    assert portal.get(path, headers=bearer(short["access_token"])).is_success


def test_persistent_system_and_legacy_expiry(portal, monkeypatch):
    """60日後もシステム資格で再発行でき、古いアクセストークン・従来キーは失効する"""
    owner, user, admin = (headers(portal, role) for role in ("provider", "consumer", "admin"))
    asset, _, path = approved(portal, owner, user)
    start = int(time())
    delta = 0
    monkeypatch.setattr(credential_policy, "clock", lambda: start + delta)
    base = {"name": "夜間集計", "kind": "shared", "project": "finance", "api_ids": [asset]}
    legacy = portal.post("/api/keys", headers=user, json=base).raise_for_status().json()
    credential = {**base, "mode": "system", "ttl_minutes": 4}
    assert portal.post("/api/credentials", headers=user, json=credential).status_code == 403
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance", "subject": "consumer", "leader": True},
    ).raise_for_status()
    client = portal.post("/api/credentials", headers=user, json=credential).raise_for_status().json()
    proof = {k: client[k] for k in ("client_id", "client_secret")}

    def exchange():
        return portal.post("/api/auth/token", json=proof).raise_for_status().json()

    assert portal.post("/api/auth/token", json=proof, headers=user).status_code == 400
    invalid = {**proof, "client_secret": "incorrect"}
    assert portal.post("/api/auth/token", json=invalid).status_code == 401
    token = exchange()
    assert token["refresh_after"] == 180
    assert portal.get(path, headers=bearer(token["access_token"])).is_success
    assert portal.get(path, headers=bearer(client["client_secret"])).status_code == 401
    assert portal.get(path, headers=bearer(legacy["secret"])).is_success
    delta = 3600
    assert portal.get(path, headers=bearer(legacy["secret"])).status_code == 401
    assert portal.get(path, headers={**user, "X-Tsugite-Key-Id": legacy["id"]}).status_code == 401
    delta = 60 * 86400
    assert portal.get(path, headers=bearer(token["access_token"])).status_code == 401
    new = exchange()
    assert new["expires_in"] == 240 and new["access_token"] != token["access_token"]
    assert portal.get(path, headers=bearer(new["access_token"])).is_success


def test_interactive_exchange_requires_registered_credential(portal):
    """本人の認証情報との交換だけを許可し、失効・他人の認証情報・ログイン単独の実行を拒否する。"""
    from app.apis.consumer.credentials import ACCESS_TOKEN_TYPE, TOKEN_EXCHANGE

    owner, user = (headers(portal, who) for who in ("provider", "consumer"))
    asset, _, path = approved(portal, owner, user)
    assert portal.get(path, headers=user).status_code == 403
    key = (
        portal.post(
            "/api/credentials",
            headers=user,
            json={
                "name": "ポータル試行",
                "project": "finance",
                "kind": "personal",
                "mode": "app",
                "api_ids": [asset],
            },
        )
        .raise_for_status()
        .json()
    )
    endpoint = f"/api/credentials/{key['id']}/token-exchange"
    data = {
        "grant_type": TOKEN_EXCHANGE,
        "subject_token_type": ACCESS_TOKEN_TYPE,
        "subject_token": user["Authorization"].split()[1],
    }
    assert portal.post(endpoint, data={**data, "grant_type": "unknown"}).status_code == 400
    assert (
        portal.post(
            endpoint, data={**data, "subject_token": owner["Authorization"].split()[1]}
        ).status_code
        == 403
    )
    issued = portal.post(endpoint, data=data).raise_for_status()
    assert issued.headers["cache-control"] == "no-store"
    assert issued.json()["issued_token_type"] == ACCESS_TOKEN_TYPE
    token = bearer(issued.json()["access_token"])
    assert portal.get(path, headers=token).is_success
    portal.delete("/api/keys/" + key["id"], headers=user).raise_for_status()
    assert portal.post(endpoint, data=data).status_code == 401
    assert portal.get(path, headers=token).status_code == 401


@pytest.mark.parametrize(
    ("mode", "kind"),
    [
        pytest.param(
            "bearer", "personal", id="bearer", marks=pytest.mark.case_detail("本人の短期キー。")
        ),
        pytest.param("app", "personal", id="app", marks=pytest.mark.case_detail("本人のアプリ認証。")),
        pytest.param(
            "system",
            "shared",
            id="system",
            marks=pytest.mark.case_detail("管理者が発行する共有用のシステム認証。"),
        ),
    ],
)
def test_issued_credential_only_calls_chosen_environment(portal, monkeypatch, mode, kind):
    """同じAPI・同じ操作に両方の承認があっても、指定外環境を両入口で拒否する。"""
    from api_auth.authorizer import handler

    owner, user, admin = (headers(portal, role) for role in ("provider", "consumer", "admin"))
    asset, resource, sandbox = approved(portal, owner, user)
    production = sandbox.replace("/sandbox/", "/production/")
    payload = {"name": "範囲確認", "kind": kind, "project": "finance", "api_ids": [asset], "mode": mode}
    if kind == "shared":
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"unit_id": "finance", "subject": "consumer", "leader": True},
        ).raise_for_status()

    def issue(fields):
        return portal.post("/api/credentials", headers=user, json={**payload, **fields})

    assert issue({"environments": {}}).status_code == 422
    assert issue({"environments": {asset: "production"}}).status_code == 403
    options = (
        portal.get("/api/credentials/options", headers=user, params={"project": "finance"})
        .raise_for_status()
        .json()
    )
    selected = next(row for row in options["assets"] if row["id"] == asset)
    assert selected["approved_environments"] == selected["shared_environments"] == ["sandbox"]

    grant = (
        portal.post(
            resource + "/requests",
            headers=user,
            json={"project": "finance", "environment": "production", "reason": "隔離検証"},
        )
        .raise_for_status()
        .json()
    )
    portal.post(
        "/api/requests/" + grant["id"],
        headers=owner,
        json={"action": "approve", "revision": grant["revision"], "reason": "同一環境の検証"},
    ).raise_for_status()
    issued = issue({"environments": {asset: "production"}}).raise_for_status().json()
    assert issued["environments"] == {asset: "production"}
    with Session(engine()) as db:
        stored = db.get(PortalKey, issued["id"])
        legacy_scopes = json.loads(stored.scopes)
        assert re.fullmatch("[0-9a-f]{32}", asset)
        assert legacy_scopes == [credential_policy.ENVIRONMENT_SCOPE_V1]
        assert all(not re.fullmatch("[0-9a-f]{32}", scope) for scope in legacy_scopes)
        assert legacy_scopes and asset not in legacy_scopes, "[credential-rollout-legacy-denies]"
        assert credential_policy.stored_scope(stored) == ([asset], {asset: "production"})
    keys = portal.get("/api/keys", headers=user).raise_for_status().json()
    assert next(k for k in keys if k["id"] == issued["id"])["environments"] == issued["environments"]

    def access(credential):
        if mode == "bearer":
            return bearer(credential["access_token"])
        response = portal.post(
            "/api/auth/token",
            headers=user if mode == "app" else {},
            json={"client_id": credential["client_id"], "client_secret": credential["client_secret"]},
        )
        return bearer(response.raise_for_status().json()["access_token"])

    token = access(issued)
    assert portal.get(production, headers=token).status_code == 200
    rejected = portal.get(sandbox, headers=token)
    assert rejected.status_code == 403, "[credential-environment-boundary]"
    assert rejected.json()["detail"] == "この認証情報では対象環境を利用できません", (
        "[credential-environment-boundary]"
    )

    monkeypatch.setenv("ORIGIN_SECRET", "synthetic-origin")

    def authorize_path(path):
        return handler(
            {
                "requestContext": {"http": {"method": "GET"}, "requestId": "env-fixture"},
                "rawPath": path,
                "headers": {
                    "x-tsugite-origin": "synthetic-origin",
                    "authorization": token["Authorization"],
                },
            },
            None,
        )["isAuthorized"]

    assert authorize_path(production)
    assert not authorize_path(sandbox)
    old = issue({}).raise_for_status().json()
    assert "environments" not in old
    old_headers = access(old)
    assert portal.get(production, headers=old_headers).status_code == 200
    assert portal.get(sandbox, headers=old_headers).status_code == 200


def test_environment_scoped_credentials_mint_with_shortest_selected_limit(portal, monkeypatch):
    """二つの商品で選んだ環境だけの最短上限を発行・更新に使い、境界時刻で拒否する。"""
    owner, user, admin = (headers(portal, role) for role in ("provider", "consumer", "admin"))
    scopes = (
        ("cap-left", "production", {"sandbox": 2, "production": 5}),
        ("cap-right", "sandbox", {"sandbox": 4, "production": 1}),
    )
    products = {}
    for slug, target, caps in scopes:
        offers = {env: {"route": "auto", "token_lifetime_minutes": cap} for env, cap in caps.items()}
        form = {**FORM, "slug": slug, "name": slug, "offers": offers}
        asset = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()
        resource = "/api/apis/" + asset["id"]
        publish_asset(portal, resource, owner).raise_for_status()
        products[asset["id"]] = (slug, target, resource, form)
        portal.put(
            "/api/credential-limits/apis/" + asset["id"],
            headers=owner,
            json={"max_minutes": 8},
        ).raise_for_status()
        for env in (target,) if slug == "cap-left" else caps:
            grant = (
                portal.post(
                    resource + "/requests",
                    headers=user,
                    json={"project": "finance", "environment": env, "reason": "合成棚卸し"},
                )
                .raise_for_status()
                .json()
            )
            assert grant["status"] == "approved"
    portal.put(
        "/api/credential-limits/units/finance", headers=admin, json={"max_minutes": 6}
    ).raise_for_status()

    def options():
        value = (
            portal.get("/api/credentials/options", headers=user, params={"project": "finance"})
            .raise_for_status()
            .json()
        )
        return value, {asset["name"]: asset for asset in value["assets"]}

    opts, choices = options()
    assert opts["max_minutes"] == 6
    assert choices["cap-left"]["max_minutes"] == 6
    assert choices["cap-left"]["environment_max_minutes"] == {"production": 5}, (
        "[credential-selected-option-limit]"
    )
    assert choices["cap-right"]["environment_max_minutes"] == {"sandbox": 4, "production": 1}
    start = int(time())
    delta = 0
    monkeypatch.setattr(credential_policy, "clock", lambda: start + delta)
    payload = {
        "name": "環境別上限の合成検証",
        "kind": "personal",
        "project": "finance",
        "mode": "bearer",
        "api_ids": list(products),
    }
    selected = {key: value[1] for key, value in products.items()}

    def issue(minutes, **extra):
        return portal.post(
            "/api/credentials", headers=user, json={**payload, "ttl_minutes": minutes, **extra}
        )

    assert issue(5, environments=selected).status_code == 422, "[environment-selected-issuance-limit]"
    first = issue(4, environments=selected).raise_for_status().json()
    assert first["expires_in"] == 240
    legacy = issue(6).raise_for_status().json()
    assert legacy["expires_in"] == 360 and "environments" not in legacy

    for slug, target, _, _ in products.values():
        other = "production" if target == "sandbox" else "sandbox"
        assert portal.get(
            f"/api/invoke/{slug}/{target}/finance/items", headers=bearer(first["access_token"])
        ).is_success
        assert (
            portal.get(
                f"/api/invoke/{slug}/{other}/finance/items", headers=bearer(first["access_token"])
            ).status_code
            == 403
        )

    cap_right = next(row for row in products.values() if row[0] == "cap-right")
    resource, form = cap_right[2:]
    current = portal.get(resource, headers=owner).raise_for_status().json()
    saved = portal.put(
        resource,
        params={"revision": current["revision"]},
        headers=owner,
        json={
            **form,
            "offers": {**form["offers"], "sandbox": {"route": "auto", "token_lifetime_minutes": 3}},
        },
    )
    saved.raise_for_status()
    opts, choices = options()
    assert opts["max_minutes"] == 6
    assert choices["cap-right"]["environment_max_minutes"] == {"sandbox": 3, "production": 1}
    assert issue(4, environments=selected).status_code == 422
    assert issue(3, environments=selected).raise_for_status().json()["expires_in"] == 180
    delta = 1
    renewed = (
        portal.post("/api/credentials/" + first["id"] + "/token", headers=user).raise_for_status().json()
    )
    assert renewed["expires_in"] == 179, "[environment-selected-mint-limit]"
    assert renewed["expires_at"] == start + 180
    assert renewed["refresh_at"] == start + 180
    delta = 179
    for slug, target, _, _ in products.values():
        assert portal.get(
            f"/api/invoke/{slug}/{target}/finance/items", headers=bearer(renewed["access_token"])
        ).is_success
    delta = 180
    for slug, target, _, _ in products.values():
        assert (
            portal.get(
                f"/api/invoke/{slug}/{target}/finance/items", headers=bearer(renewed["access_token"])
            ).status_code
            == 401
        )
    assert portal.get(
        "/api/invoke/cap-left/production/finance/items", headers=bearer(legacy["access_token"])
    ).is_success


def test_scoped_credential_release_does_not_block_legacy_issue(portal, monkeypatch):
    """互換版の確認前は環境限定発行だけを拒否し、旧形式の発行と一覧は維持する。"""
    from app.core import scoped_release

    owner, user = (headers(portal, role) for role in ("provider", "consumer"))
    product, _, path = approved(portal, owner, user)
    payload = {
        "project": "finance",
        "name": "互換版の移行確認",
        "kind": "personal",
        "mode": "bearer",
        "api_ids": [product],
    }
    before = portal.get("/api/keys", headers=user).raise_for_status().json()
    monkeypatch.setattr(scoped_release, "local_demo", lambda: False)
    monkeypatch.delenv("TSUGITE_SCOPE_WRITE_FLOOR", raising=False)
    assert (
        portal.get("/api/me", headers=user).raise_for_status().json()["scoped_write_available"] is False
    )
    pending = portal.post(
        "/api/credentials", headers=user, json={**payload, "environments": {product: "sandbox"}}
    )
    assert pending.status_code == 503
    assert portal.get("/api/keys", headers=user).raise_for_status().json() == before
    issued = portal.post("/api/credentials", headers=user, json=payload).raise_for_status().json()
    assert portal.get(path, headers=bearer(issued["access_token"])).status_code == 200
