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


def test_unbound_operation_fails_at_startup():
    """新しいAPIに対応する認可定義がなければ起動時に検出する。"""
    app = FastAPI()
    app.get("/api/unbound", dependencies=[Depends(portal_access)])(lambda: {})
    with pytest.raises(ValueError, match="GET /api/unbound"):
        bind_routes(app)
