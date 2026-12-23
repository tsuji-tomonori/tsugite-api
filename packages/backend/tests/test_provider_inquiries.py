"""提供元へ明示共有した受付の限定読取・回答・解除を実APIで検査する。"""

from uuid import uuid4

from app.apis.organization import unit_summaries
from app.apis.tasks import provider_inquiries
from app.core.auth import DEMO_GROUPS
from botocore.exceptions import EndpointConnectionError
from tsugite_db.models import Affiliation, Member
from tsugite_db.session import session

from tests.support.catalog import FORM, headers, publish_asset

PATH = "/api/provider-inquiries"


def create_asset(portal, provider):
    asset = portal.post("/api/apis", headers=provider, json=FORM).raise_for_status().json()
    publish_asset(portal, "/api/apis/" + asset["id"], provider).raise_for_status()
    return asset


def test_provider_inquiry_sharing_assignment_and_revocation(portal, monkeypatch):
    """運営受付を混ぜず、同じ提供元の別人・取消済み・所属失効からも拒否する。"""
    monkeypatch.setitem(DEMO_GROUPS, "provider-peer", ["own-supply"])
    customer, provider, peer, admin = (
        headers(portal, who) for who in ("consumer", "provider", "provider-peer", "admin")
    )
    asset = create_asset(portal, provider)
    old = uuid4()
    portal.post(
        "/api/inquiries",
        headers=customer,
        json={"inquiry_id": str(old), "question": "運営だけの合成受付"},
    ).raise_for_status()
    assert portal.get(PATH + "/" + old.hex, headers=provider).status_code == 404
    key = uuid4()
    path = PATH + "/" + key.hex
    payload = {
        "inquiry_id": str(key),
        "asset_id": asset["id"],
        "title": "合成の仕様相談",
        "question": "対象商品のこの項目を教えてください。",
    }
    assert portal.post(PATH, headers=customer, json=payload).status_code == 422, (
        "[provider-inquiry-consent]"
    )
    assert (
        portal.post(PATH, headers=customer, json={**payload, "share_with_provider": False}).status_code
        == 422
    )
    assert portal.get(PATH, headers=customer).raise_for_status().json() == []
    payload["share_with_provider"] = True
    row = portal.post(PATH, headers=customer, json=payload).raise_for_status().json()
    assert row["status"] == "未割当"
    assert portal.post(PATH, headers=customer, json=payload).raise_for_status().json() == row
    assert (
        portal.post(PATH, headers=customer, json={**payload, "title": "再送時に別の件名"}).status_code
        == 409
    )
    assert portal.post(PATH, headers=peer, json=payload).status_code == 409
    assert portal.get(path, headers=provider).status_code == 404
    assert portal.get(path, headers=admin).status_code == 404
    triage = portal.get(PATH, params={"scope": "triage"}, headers=admin).raise_for_status().json()
    assert len(triage) == 1 and triage[0]["title"] is None and "question" not in triage[0]
    assert portal.get(PATH, params={"scope": "triage"}, headers=peer).status_code == 403
    candidates = portal.get(path + "/assignment", headers=admin).raise_for_status().json()
    assert {p["subject"] for p in candidates} == {"provider", "provider-peer"}
    assert portal.get(path + "/assignment", headers=provider).status_code == 403
    for out_of_scope in ("consumer", "auditor"):
        assert (
            portal.put(
                path + "/assignment", headers=admin, json={"assignee": out_of_scope, "revision": 1}
            ).status_code
            == 422
        )
    assigned = (
        portal.put(path + "/assignment", headers=admin, json={"assignee": "provider", "revision": 1})
        .raise_for_status()
        .json()
    )
    assert assigned["revision"] == 2 and assigned["status"] == "回答待ち"
    assert portal.get(path, headers=peer).status_code == 404, "[provider-inquiry-assignee-only]"
    assert portal.get(PATH, params={"scope": "assigned"}, headers=peer).raise_for_status().json() == []
    rows = portal.get(PATH, params={"scope": "assigned"}, headers=provider).raise_for_status().json()
    assert [r["inquiry_id"] for r in rows] == [key.hex] and "question" not in rows[0]
    detail = portal.get(path, headers=provider).raise_for_status().json()
    assert detail["question"] == payload["question"]
    assert set(detail).isdisjoint({"requester", "subject", "email", "sender_name"})
    assert (
        portal.put(
            path + "/reply", headers=peer, json={"answer": "対象外の回答", "revision": 2}
        ).status_code
        == 404
    )
    with monkeypatch.context() as change:
        change.setitem(DEMO_GROUPS, "provider", ["use-supply"])
        assert portal.get(path, headers=provider).status_code == 404, "[provider-inquiry-live-role]"
    released = (
        portal.put(path + "/assignment", headers=admin, json={"assignee": None, "revision": 2})
        .raise_for_status()
        .json()
    )
    assert released["revision"] == 3
    assert portal.get(path, headers=provider).status_code == 404
    assert (
        portal.put(
            path + "/reply", headers=provider, json={"answer": "古い担当者", "revision": 2}
        ).status_code
        == 404
    )
    assert (
        portal.put(
            path + "/assignment", headers=admin, json={"assignee": "provider", "revision": 2}
        ).status_code
        == 409
    )
    reassigned = (
        portal.put(path + "/assignment", headers=admin, json={"assignee": "provider", "revision": 3})
        .raise_for_status()
        .json()
    )
    answer = {"answer": "仕様書の一覧をご覧ください。", "revision": reassigned["revision"]}
    answered = portal.put(path + "/reply", headers=provider, json=answer).raise_for_status().json()
    assert answered["status"] == "利用者確認待ち"
    assert (
        portal.put(
            path + "/reply", headers=provider, json={**answer, "answer": "二重書き込み"}
        ).status_code
        == 409
    )
    assert portal.get(path, headers=customer).raise_for_status().json()["answer"] == answer["answer"]
    assert (
        portal.put(
            path + "/confirmation", headers=peer, params={"revision": answered["revision"]}
        ).status_code
        == 404
    )
    confirmed = (
        portal.put(path + "/confirmation", headers=customer, params={"revision": answered["revision"]})
        .raise_for_status()
        .json()
    )
    assert confirmed["status"] == "完了"
    assert portal.get("/api/inquiries", headers=customer).json()[0]["inquiry_id"] == old.hex


def test_real_group_selection_uses_only_own_and_excludes_inactive(portal, monkeypatch):
    """合成名簿応答だけを使い、実装が提供者グループだけを読むことを照合する。"""
    headers(portal, "admin")
    active, inactive, deleted, disabled = ("provider", "revoked-user", "removed-user", "disabled-user")

    class Directory:
        def list_users_in_group(self, *, UserPoolId, GroupName, NextToken=None):
            assert (UserPoolId, GroupName) == ("synthetic-pool", "own-supply")
            keys = (active, inactive) if NextToken is None else (deleted, disabled)
            result = {
                "Users": [
                    {"Enabled": key != disabled, "Attributes": [{"Name": "sub", "Value": key}]}
                    for key in keys
                ],
            }
            if NextToken is None:
                result["NextToken"] = "next"
            return result

    monkeypatch.setattr(unit_summaries, "identity_client", Directory)
    monkeypatch.setattr(provider_inquiries, "external_groups", lambda _db, _keys: {"supply": ["supply"]})
    monkeypatch.setattr(provider_inquiries, "settings", lambda: {"pool_id": "synthetic-pool"})
    monkeypatch.setattr(provider_inquiries, "local_demo", lambda: False)
    db_source = session()
    db = next(db_source)
    try:
        db.add(Member(subject=deleted, username=deleted, project="supply", role="", deleted=True))
        db.add(Affiliation(subject=active, unit_id="supply", title="", leader=False, active=True))
        db.add(Affiliation(subject=inactive, unit_id="supply", title="", leader=False, active=False))
        db.commit()
        assert provider_inquiries.live_provider_subjects(db, "supply") == {active}
    finally:
        db_source.close()


def test_deleting_product_revokes_assigned_inquiry(portal):
    """商品を削除した後は元担当が見られず、本人の受付と無関係な割当は保持する。"""
    customer, provider, admin = (headers(portal, who) for who in ("consumer", "provider", "admin"))
    asset = create_asset(portal, provider)
    other = (
        portal.post(
            "/api/apis",
            headers=provider,
            json={**FORM, "name": "合成の別商品", "slug": "inquiry-other-product"},
        )
        .raise_for_status()
        .json()
    )
    publish_asset(portal, "/api/apis/" + other["id"], provider).raise_for_status()
    keys = [uuid4(), uuid4()]
    for key, product in zip(keys, (asset, other), strict=True):
        portal.post(
            PATH,
            headers=customer,
            json={
                "inquiry_id": str(key),
                "asset_id": product["id"],
                "title": "合成件名",
                "question": "合成の問い合わせです。",
                "share_with_provider": True,
            },
        ).raise_for_status()
        portal.put(
            PATH + "/" + key.hex + "/assignment",
            headers=admin,
            json={"assignee": "provider", "revision": 1},
        ).raise_for_status()
    target = "/api/apis/" + asset["id"]
    revision = portal.get(target, headers=provider).raise_for_status().json()["revision"]
    portal.delete(target, headers=provider, params={"revision": revision}).raise_for_status()
    gone, visible = (PATH + "/" + key.hex for key in keys)
    assert portal.get(gone, headers=provider).status_code == 404
    before = portal.get(gone, headers=customer).raise_for_status().json()
    assert before["status"] == "未割当" and before["revision"] == 3
    assert portal.get(visible, headers=provider).raise_for_status().json()["status"] == "回答待ち"


def test_provider_inquiry_contract_missing_target_and_premature_confirmation(portal):
    """共有先または受付が存在しなければ404、回答前の本人確認は409で受付を変更しない。"""
    customer, provider, admin = (headers(portal, role) for role in ("consumer", "provider", "admin"))
    published = create_asset(portal, provider)
    draft = (
        portal.post(
            "/api/apis",
            headers=provider,
            json={**FORM, "name": "未公開の合成API", "slug": "inquiry-draft"},
        )
        .raise_for_status()
        .json()
    )
    key, absent = uuid4(), uuid4().hex
    payload = {
        "inquiry_id": str(key),
        "title": "合成件名",
        "question": "合成の問い合わせです。",
        "share_with_provider": True,
    }
    for asset_id in (uuid4().hex, draft["id"]):
        response = portal.post(PATH, headers=customer, json={**payload, "asset_id": asset_id})
        assert response.status_code == 404
        assert response.json()["detail"] == "共有できる提供先がありません"
    assert portal.get(PATH, headers=customer).raise_for_status().json() == []
    target = f"{PATH}/{absent}/assignment"
    assert portal.get(target, headers=admin).status_code == 404
    assert (
        portal.put(target, headers=admin, json={"assignee": "provider", "revision": 1}).status_code
        == 404
    )
    created = (
        portal.post(PATH, headers=customer, json={**payload, "asset_id": published["id"]})
        .raise_for_status()
        .json()
    )
    confirmation = portal.put(
        f"{PATH}/{key.hex}/confirmation",
        headers=customer,
        params={"revision": created["revision"]},
    )
    assert confirmation.status_code == 409
    assert confirmation.json()["detail"] == "提供元の回答を待ってください"
    assert portal.get(f"{PATH}/{key.hex}", headers=customer).raise_for_status().json() == created


def test_provider_inquiry_contract_fails_closed_on_live_directory_outage(portal, monkeypatch):
    """提供者グループを確認できない五つの経路が503で止まり、本文も変更も残らない。"""
    customer, provider, admin = (headers(portal, role) for role in ("consumer", "provider", "admin"))
    asset, key = create_asset(portal, provider), uuid4()
    detail = f"{PATH}/{key.hex}"
    target = detail + "/assignment"
    reply = detail + "/reply"
    portal.post(
        PATH,
        headers=customer,
        json={
            "inquiry_id": str(key),
            "asset_id": asset["id"],
            "title": "合成件名",
            "question": "障害時に他者へ出してはいけない合成本文です。",
            "share_with_provider": True,
        },
    ).raise_for_status()
    assigned = (
        portal.put(target, headers=admin, json={"assignee": "provider", "revision": 1})
        .raise_for_status()
        .json()
    )
    before = portal.get(detail, headers=customer).raise_for_status().json()
    calls = []

    class UnavailableDirectory:
        def list_users_in_group(self, *, UserPoolId, GroupName):
            calls.append((UserPoolId, GroupName))
            raise EndpointConnectionError(endpoint_url="https://synthetic-directory.invalid")

    with monkeypatch.context() as outage:
        outage.setattr(provider_inquiries, "local_demo", lambda: False)
        outage.setattr(provider_inquiries, "settings", lambda: {"pool_id": "synthetic-pool"})
        outage.setattr(provider_inquiries, "external_groups", lambda _db, keys: {k: [k] for k in keys})
        outage.setattr(unit_summaries, "identity_client", UnavailableDirectory)
        attempts = (
            ("GET", PATH, provider, {"params": {"scope": "assigned"}}),
            ("GET", detail, provider, {}),
            ("GET", target, admin, {}),
            ("PUT", target, admin, {"json": {"assignee": "provider", "revision": assigned["revision"]}}),
            (
                "PUT",
                reply,
                provider,
                {"json": {"answer": "書いてはならない回答", "revision": assigned["revision"]}},
            ),
        )
        for method, url, actor, kwargs in attempts:
            response = portal.request(method, url, headers=actor, **kwargs)
            assert response.status_code == 503, (method, url)
            assert response.json()["detail"] == "現在の提供元の所属を確認できません"
            assert before["question"] not in response.text
        assert calls == [("synthetic-pool", "own-supply")] * len(attempts)
        assert portal.get(detail, headers=customer).raise_for_status().json() == before
    assert portal.get(detail, headers=provider).raise_for_status().json()["status"] == "回答待ち"
