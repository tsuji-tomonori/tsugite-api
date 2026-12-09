"""商品の関心集計を実際のポータル操作で検証する。"""

from uuid import uuid4

import pytest

from tests.support.catalog import FORM, headers, publish_asset
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("interest"))
def test_department_interest_history(states, portal):
    """部署の閲覧設定とリーダーの変更直後から、同じ利用者の照会結果が形式仕様と一致する。"""
    admin, user = headers(portal, "admin"), headers(portal, "consumer")
    portal.get("/api/me", headers=user).raise_for_status()
    for step in states:
        portal.put(
            "/api/workspace/units/sales",
            headers=admin,
            json={"kind": "department", "name": "営業", "interest_access": step["mode"]},
        ).raise_for_status()
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"unit_id": "sales", "subject": "consumer", "leader": step["leader"]},
        ).raise_for_status()
        saved = portal.get("/api/workspace", headers=admin).raise_for_status().json()
        assert (
            next(item for item in saved["units"] if item["id"] == "sales")["interest_access"]
            == step["mode"]
        )
        response = portal.put("/api/workspace/units/sales/state", headers=admin, json={"stopped": False})
        assert response.raise_for_status().json()["interest_access"] == step["mode"]
        portal.get("/api/me", headers=user).raise_for_status()
        result = portal.get("/api/catalog-interest", headers=user, params={"scope": "sales"})
        assert result.status_code == (200 if step["allowed"] else 403)
        if step["allowed"]:
            assert result.json()["active"] == result.json()["registered"] == 1
        assert portal.get("/api/catalog-interest?scope=*", headers=user).status_code == 403


def test_product_interest(portal, monkeypatch):
    """未申請の閲覧者・複数閲覧・検索再取得を区別し、提供プロジェクトのリーダーだけに明細を返す。"""
    from app.apis.discover import chat

    admin, owner, user = (headers(portal, who) for who in ("admin", "provider", "consumer"))
    key = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    url = "/api/apis/" + key
    screen = {**user, "X-Tsugite-Screen": "api"}
    assert portal.get(url, headers=screen).status_code == 404
    publish_asset(portal, url, owner).raise_for_status()
    for _ in range(2):
        portal.get(url, headers=screen).raise_for_status()
    portal.get(url, headers={**user, "X-Tsugite-Screen": "apply"}).raise_for_status()
    question = "棚卸しができる商品はありますか"
    monkeypatch.setattr(chat, "ask", lambda *_: {"kind": "catalog", "answer": "在庫", "keys": [key]})
    job = str(uuid4())
    portal.post("/api/chat", headers=user, json={"job_id": job, "question": question}).raise_for_status()
    for _ in range(2):
        portal.get("/api/chat", headers=user, params={"job_id": job}).raise_for_status()
    endpoint = "/api/catalog-interest"
    assert portal.get(endpoint, headers=owner, params={"scope": "supply"}).status_code == 403
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "provider", "unit_id": "supply", "leader": True},
    ).raise_for_status()
    portal.get("/api/me", headers=owner).raise_for_status()
    for who, scope, count in ((admin, "*", 4), (owner, "supply", 1)):
        report = (
            portal.get(endpoint, headers=who, params={"scope": scope, "asset_id": key})
            .raise_for_status()
            .json()
        )
        assert report["registered"] == count and report["active"] == (2 if scope == "*" else 1)
        assert (report["product_count"], report["history_count"]) == (1, 3)
        assert report["products"] == [
            {"id": key, "name": FORM["name"], "views": 2, "visitors": 1, "searches": 1}
        ]
        assert [r["question"] for r in report["history"]] == [question, "", ""]
        assert all(
            r["subject"] == "consumer" and r["projects"] == ["finance"] for r in report["history"]
        )
    assert portal.get(endpoint, headers=owner, params={"scope": "finance"}).status_code == 403
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "consumer", "unit_id": "finance", "leader": True},
    ).raise_for_status()
    report = (
        portal.get(endpoint, headers=user, params={"scope": "finance", "asset_id": key})
        .raise_for_status()
        .json()
    )
    assert report["products"] == report["history"] == []
    assert (report["product_count"], report["history_count"]) == (0, 0)


def test_interest_population_pages(portal, monkeypatch):
    """全ページの有効利用者を数え、削除済み・無効・識別子のない利用者を除き、取得障害は503を返す。"""
    from unittest.mock import Mock

    from app.apis.organization import catalog_interest
    from botocore.exceptions import EndpointConnectionError
    from sqlalchemy.orm import Session
    from tsugite_db.models import Member
    from tsugite_db.session import engine

    with Session(engine()) as db:
        db.add(Member(subject="removed", username="削除済み", project="", role="", deleted=True))
        db.commit()
    admin = headers(portal, "admin")
    client = Mock()
    monkeypatch.setattr(catalog_interest, "local_demo", lambda: False)
    monkeypatch.setattr(catalog_interest, "pool", lambda: "pool")
    monkeypatch.setattr(catalog_interest, "identity_client", lambda: client)
    pages = client.get_paginator.return_value

    def account(sub, enabled):
        return {"Attributes": [{"Name": "sub", "Value": sub}], "Enabled": enabled}

    pages.paginate.return_value = [
        {"Users": [account("one", True), account("removed", True), account("disabled", False)]},
        {"Users": [account("two", True), {"Attributes": []}]},
    ]
    assert (
        portal.get("/api/catalog-interest", headers=admin).raise_for_status().json()["registered"] == 2
    )
    pages.paginate.side_effect = EndpointConnectionError(endpoint_url="example")
    assert portal.get("/api/catalog-interest", headers=admin).status_code == 503
