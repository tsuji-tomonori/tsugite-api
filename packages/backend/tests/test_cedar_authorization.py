"""Cedarの認可をAPI境界・画面・商品所有者について検証する。"""

import pytest
from app.authorization.boundary import bind_routes, portal_access
from fastapi import Depends, FastAPI

from tests.support.catalog import FORM, headers


def test_portal_policy_boundary(portal):
    """画面とAPIが管理権限に従い、他の提供元の商品を変更できない。"""
    member = headers(portal, "consumer")
    admin = headers(portal, "admin")
    provider = headers(portal, "provider")
    for identity, permitted in [(member, False), (admin, True)]:
        screens = portal.get("/api/me", headers=identity).raise_for_status().json()["allowed_screens"]
        assert ("members" in screens) is permitted
        assert portal.get("/api/members", headers=identity).status_code == (200 if permitted else 403)
    assert portal.get("/api/members").status_code == 401
    assert (
        portal.post("/api/apis", headers=provider, json={**FORM, "owner": "finance"}).status_code == 403
    )
    assert portal.post("/api/apis", headers=provider, json={}).status_code == 422
    asset = portal.post("/api/apis", headers=provider, json=FORM).raise_for_status().json()
    url = f"/api/apis/{asset['id']}/policy"
    assert portal.get(url, headers=member).status_code == 403
    assert portal.get(url, headers=provider).status_code == 200


def test_stale_provider_token_uses_current_membership(portal):
    """所属解除前に発行したトークンでも、現在のDB所属からCedar主体を構築する。"""
    admin = headers(portal, "admin")
    provider = headers(portal, "provider")
    asset = portal.post("/api/apis", headers=provider, json=FORM).raise_for_status().json()
    portal.delete(
        "/api/workspace/memberships",
        headers=admin,
        params={"subject": "provider", "unit_id": "supply"},
    ).raise_for_status()

    assert (
        "inventory"
        not in portal.get("/api/me", headers=provider).raise_for_status().json()["allowed_screens"]
    )
    assert portal.get(f"/api/apis/{asset['id']}/policy", headers=provider).status_code == 403
    assert (
        portal.post(
            "/api/apis", headers=provider, json={**FORM, "slug": "stale-provider-token"}
        ).status_code
        == 403
    )


def test_unbound_operation_fails_at_startup():
    """新しいAPIに対応する認可定義がなければ起動時に検出する。"""
    app = FastAPI()
    app.get("/api/unbound", dependencies=[Depends(portal_access)])(lambda: {})
    with pytest.raises(ValueError, match="GET /api/unbound"):
        bind_routes(app)


def test_routes_outside_cedar_have_dedicated_boundaries(portal, monkeypatch):
    """公開・デモ・専用認証の全経路を実際の登録と照合し、匿名呼び出しの境界を確認する。"""
    from app.authorization.boundary import SESSION_ROUTES
    from app.main import create_app

    public = {"GET /api/health", "GET /api/config"}
    demo = "POST /api/demo/{persona}"
    session = {"POST /api/auth/session", "DELETE /api/auth/session"}
    exchanges = {"POST /api/auth/token", "POST /api/credentials/{key_id}/token-exchange"}
    assert SESSION_ROUTES == public | session | exchanges | {demo}
    for operation in public:
        assert portal.get(operation.split()[1]).status_code == 200
    assert (
        portal.post("/api/demo/consumer", headers={"Origin": "https://elsewhere.test"}).status_code
        == 403
    )
    assert portal.post("/api/auth/session").status_code == 401
    assert "Max-Age=0" in portal.delete("/api/auth/session").headers["set-cookie"]
    for operation in exchanges:
        path = operation.split()[1].replace("{key_id}", "absent")
        response = portal.post(path, data={"grant_type": "client_credentials"})
        assert 400 <= response.status_code < 500 and "access_token" not in response.json()
    monkeypatch.delenv("TSUGITE_DEMO")
    assert "/api/demo/{persona}" not in create_app().openapi()["paths"]
