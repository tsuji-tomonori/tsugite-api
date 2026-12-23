"""商品の提供者が購読者の操作権限を設定し、解除できることを確認する。"""

from tests.support.catalog import approved, headers, invocation_headers


def test_subscriber_operation_policy_is_scoped_and_resettable(portal):
    """提供者は購読者に仕様内の操作を設定でき、解除すると個別設定が一覧から消える。"""
    owner, user = (headers(portal, name) for name in ("provider", "consumer"))
    _, product, _ = approved(portal, owner, user)
    url = product + "/operation-policy"
    policy = portal.get(url, headers=owner).raise_for_status().json()
    assert policy["operations"] == ["GET /items"] and policy["permissions"] == {}
    subject = portal.get("/api/me", headers=user).raise_for_status().json()["subject"]
    assert subject in {entry["subject"] for entry in policy["members"]}
    assert portal.get(url, headers=user).status_code == 403

    def save(who, operations):
        return portal.put(url, headers=owner, json={"subject": who, "operations": operations})

    assert save(subject, ["DELETE /undefined"]).status_code == 422
    assert save("missing", []).status_code == 422
    for ops in (["GET /items"], [], None):
        assert save(subject, ops).raise_for_status().json() == {"subject": subject, "operations": ops}
        saved = portal.get(url, headers=owner).raise_for_status().json()["permissions"]
        assert saved == ({} if ops is None else {subject: ops})


def test_scoped_operation_rule_intersects_without_changing_shared_grants_or_keys(portal):
    """同じ利用者・版・環境・共有プロジェクトだけを既存制限に追加し、保存済みキーは書き換えない。"""
    owner, user = (headers(portal, name) for name in ("provider", "consumer"))
    _, product, path = approved(portal, owner, user)
    url = product + "/operation-policy"
    scope = {"project": "finance", "environment": "sandbox"}
    operations = {"subject": "consumer", "operations": [], **scope}
    token = invocation_headers(portal, user)
    assert portal.get(path, headers=token).status_code == 200

    assert portal.put(url, headers=user, json=operations).status_code == 403
    for patch in ({"environment": "production"}, {"project": "missing"}, {"subject": "provider"}):
        assert portal.put(url, headers=owner, json={**operations, **patch}).status_code == 422
    assert portal.get(path, headers=token).status_code == 200

    assert portal.put(url, headers=owner, json=operations).raise_for_status().json() == operations
    assert portal.get(url, headers=owner, params=scope).raise_for_status().json()["permissions"] == {
        "consumer": []
    }
    assert portal.get(url, headers=owner).raise_for_status().json()["permissions"] == {}
    assert portal.get(path, headers=token).status_code == 403
    assert portal.put(url, headers=owner, json={**operations, "operations": None}).is_success
    assert portal.get(path, headers=token).status_code == 200

    global_policy = {"subject": "consumer", "operations": []}
    assert portal.put(url, headers=owner, json=global_policy).is_success
    assert portal.put(url, headers=owner, json={**operations, "operations": ["GET /items"]}).is_success
    assert portal.get(path, headers=token).status_code == 403


def test_scoped_operation_keeps_legacy_global_values_and_guards_writes(portal, monkeypatch):
    """互換版前は追加制限を保存せず、個別解除後は従来の空欄と許可操作を戻す。"""
    import json

    from app.core import scoped_release
    from app.core.scoped_operation_compat import marker_keys
    from sqlalchemy.orm import Session
    from tsugite_db.models import CredentialRule
    from tsugite_db.session import engine

    owner, user = (headers(portal, role) for role in ("provider", "consumer"))
    key, product, path = approved(portal, owner, user)
    url = product + "/operation-policy"
    scope = {"project": "finance", "environment": "sandbox"}
    subject = {"subject": "consumer"}
    selected = {**subject, **scope, "operations": []}
    token = invocation_headers(portal, user)
    gate = scoped_release.local_demo
    monkeypatch.setattr(scoped_release, "local_demo", lambda: False)
    monkeypatch.delenv("TSUGITE_SCOPE_WRITE_FLOOR", raising=False)
    assert portal.put(url, headers=owner, json=selected).status_code == 503
    assert portal.get(url, headers=owner, params=scope).raise_for_status().json()["permissions"] == {}
    assert portal.get(path, headers=token).status_code == 200
    monkeypatch.setattr(scoped_release, "local_demo", gate)
    assert portal.put(url, headers=owner, json=selected).is_success
    basic, shadow = marker_keys(key, "consumer")
    with Session(engine()) as db:
        assert json.loads(db.get(CredentialRule, basic).ops) == []
        assert db.get(CredentialRule, shadow).ops is None
    assert portal.put(url, headers=owner, json={**subject, "operations": ["GET /items"]}).is_success
    assert portal.get(url, headers=owner).raise_for_status().json()["permissions"] == {
        "consumer": ["GET /items"]
    }
    assert portal.get(path, headers=token).status_code == 403
    assert portal.put(url, headers=owner, json={**selected, "operations": None}).is_success
    with Session(engine()) as db:
        assert json.loads(db.get(CredentialRule, basic).ops) == ["GET /items"]
        assert db.get(CredentialRule, shadow) is None
    assert portal.get(path, headers=token).status_code == 200
    assert portal.put(url, headers=owner, json={**subject, "operations": []}).is_success
    assert portal.put(url, headers=owner, json=selected).is_success
    assert portal.put(url, headers=owner, json={**selected, "operations": None}).is_success
    with Session(engine()) as db:
        assert json.loads(db.get(CredentialRule, basic).ops) == []
        assert db.get(CredentialRule, shadow) is None
    assert portal.get(path, headers=token).status_code == 403


def test_scoped_operation_persisted_lifecycle(portal):
    """提供者が同じ承認済み対象の操作を保存・参照・変更し、個別制限だけを解除する。"""
    owner, consumer = (headers(portal, role) for role in ("provider", "consumer"))
    _, product, _ = approved(portal, owner, consumer)
    endpoint = product + "/operation-policy"
    scope = {"project": "finance", "environment": "sandbox"}
    subject = "consumer"

    def settings():
        return portal.get(endpoint, headers=owner, params=scope).raise_for_status().json()["permissions"]

    assert settings() == {}
    for permissions in ([], ["GET /items"], None):
        payload = {**scope, "subject": subject, "operations": permissions}
        assert portal.put(endpoint, headers=owner, json=payload).raise_for_status().json() == payload
        assert settings() == ({} if permissions is None else {subject: permissions})
