"""環境ごとの自動承認と呼び出し時のアクセストークン上限を確認する。"""

from time import time

from app.core import credential_policy, scoped_release

from tests.support.catalog import FORM, headers, publish_asset


def department(portal, admin, key, parent=""):
    portal.put(
        "/api/workspace/units/" + key,
        headers=admin,
        json={"kind": "department", "name": "合成部署 " + key, "parent": parent},
    ).raise_for_status()


def product(portal, owner, config):
    initial = portal.post("/api/apis", headers=owner, json=config).raise_for_status().json()
    url = "/api/apis/" + initial["id"]
    publish_asset(portal, url, owner).raise_for_status()
    return url, initial["id"]


def test_environment_department_approval_preserves_consent_and_manual_route(portal):
    """同じ利用者でも選択環境と所属で自動・手動を分け、規約と回答を先に検査する。"""
    admin, owner, user = (headers(portal, role) for role in ("admin", "provider", "consumer"))
    department(portal, admin, "synthetic-quality")
    department(portal, admin, "synthetic-warehouse", "synthetic-quality")
    subject = portal.get("/api/me", headers=user).raise_for_status().json()["subject"]
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": subject, "unit_id": "synthetic-warehouse"},
    ).raise_for_status()
    terms = {"sandbox": "検証用規約", "production": "本番用規約"}
    fields = [{"label": "計画番号", "required": True, "allowed_values": ["PLAN-01"]}]
    config = {
        **FORM,
        "offers": {
            env: {
                "route": "department_provider",
                "terms": terms[env],
                "fields": fields,
                "auto_department": department,
            }
            for env, department in (
                ("sandbox", "synthetic-warehouse"),
                ("production", "synthetic-quality"),
            )
        },
    }
    url, _ = product(portal, owner, config)
    private = portal.get(url, headers=owner).raise_for_status().json()
    public = portal.get(url, headers=user).raise_for_status().json()
    assert (
        portal.put(url, headers=user, json=config, params={"revision": private["revision"]}).status_code
        == 403
    )
    assert private["offers"]["sandbox"]["auto_department"] == "synthetic-warehouse"
    for env, status, stage in (("sandbox", "approved", None), ("production", "pending", "department")):
        rule = public["offers"][env]
        assert rule["conditional_approval"] and "auto_department" not in rule
        assert rule["terms"] == terms[env] and rule["fields"] == [
            {"label": "計画番号", "required": True}
        ]
        draft = {"environment": env, "project": "finance", "reason": "計画に沿う棚卸し"}
        assert portal.post(url + "/requests", headers=user, json=draft).status_code == 409
        draft["offer_version"] = rule["version"]
        assert (
            portal.post(
                url + "/requests", headers=user, json={**draft, "answers": {"計画番号": "PLAN-01"}}
            ).status_code
            == 422
        )
        assert (
            portal.post(
                url + "/requests", headers=user, json={**draft, "terms_accepted": True}
            ).status_code
            == 422
        )
        response = (
            portal.post(
                url + "/requests",
                headers=user,
                json={**draft, "terms_accepted": True, "answers": {"計画番号": "PLAN-01"}},
            )
            .raise_for_status()
            .json()
        )
        assert response["status"] == status and response["stage"] == stage, (
            "[environment-department-match]"
        )
        assert response["application"]["terms"] == terms[env]
        assert response["application"]["answers"] == {"計画番号": "PLAN-01"}
        assert response["application"]["steps"] == ([] if not stage else ["department", "provider"])


def test_environment_token_cap_isolated_and_legacy_setting_preserved(portal, monkeypatch):
    """環境の上限だけを短縮すると、その環境だけで発行済みトークンの次の呼び出しから適用する。"""
    admin, owner, user = (headers(portal, role) for role in ("admin", "provider", "consumer"))
    config = {
        **FORM,
        "offers": {
            "sandbox": {"route": "auto", "token_lifetime_minutes": 30},
            "production": {"route": "auto", "token_lifetime_minutes": 45},
        },
    }
    url, key = product(portal, owner, config)
    for scope, actor, cap in (("apis/" + key, owner, 50), ("units/finance", admin, 40)):
        portal.put(
            "/api/credential-limits/" + scope,
            headers=actor,
            json={"max_minutes": cap},
        ).raise_for_status()
    for env in config["offers"]:
        result = (
            portal.post(
                url + "/requests",
                headers=user,
                json={"environment": env, "project": "finance", "reason": "合成棚卸し"},
            )
            .raise_for_status()
            .json()
        )
        assert result["status"] == "approved"

    start = int(time())
    delta = 0
    monkeypatch.setattr(credential_policy, "clock", lambda: start + delta)
    key_data = {
        "name": "合成の従来キー",
        "mode": "bearer",
        "kind": "personal",
        "project": "finance",
        "api_ids": [key],
        "ttl_minutes": 40,
    }
    issued = portal.post("/api/credentials", headers=user, json=key_data).raise_for_status().json()
    assert issued["expires_in"] == 40 * 60
    auth = {"Authorization": "Bearer " + issued["access_token"]}

    def invoke(env):
        return portal.get("/api/invoke/" + FORM["slug"] + "/" + env + "/finance/items", headers=auth)

    def edit(offers):
        detail = portal.get(url, headers=owner).raise_for_status().json()
        saved = (
            portal.put(
                url,
                headers=owner,
                params={"revision": detail["revision"]},
                json={**FORM, "offers": offers},
            )
            .raise_for_status()
            .json()
        )
        assert saved["published"]
        return portal.get(url, headers=owner).raise_for_status().json()["offers"]

    assert invoke("sandbox").status_code == invoke("production").status_code == 200
    overwrite = edit(
        {"sandbox": {"route": "auto", "token_lifetime_minutes": 3}, "production": {"route": "auto"}}
    )
    assert {env: value["token_lifetime_minutes"] for env, value in overwrite.items()} == {
        "sandbox": 3,
        "production": 45,
    }
    public = portal.get(url, headers=user).raise_for_status().json()["offers"]
    assert not any("token_lifetime_minutes" in rule for rule in public.values())
    delta = 3 * 60 - 1
    assert invoke("sandbox").status_code == invoke("production").status_code == 200
    delta = 3 * 60
    assert invoke("sandbox").status_code == 401, "[environment-token-cap]"
    assert invoke("production").status_code == 200
    restored = edit(
        {"sandbox": {"route": "auto", "token_lifetime_minutes": None}, "production": {"route": "auto"}}
    )
    assert "token_lifetime_minutes" not in restored["sandbox"]
    assert restored["production"]["token_lifetime_minutes"] == 45


def test_environment_auto_department_survives_old_edit_and_tracks_transfer(portal):
    """旧形式の編集で部署条件を保ち、組織の移管前案内と確定結果を同じ設定で照合する。"""
    admin, owner = (headers(portal, role) for role in ("admin", "provider"))
    for key in ("old-warehouse", "new-warehouse"):
        department(portal, admin, key)
    config = {**FORM, "offers": {"sandbox": {"auto_department": "old-warehouse"}}}
    url, _ = product(portal, owner, config)
    detail = portal.get(url, headers=owner).raise_for_status().json()
    portal.put(
        url,
        headers=owner,
        params={"revision": detail["revision"]},
        json={**FORM, "offers": {"sandbox": {"route": "provider"}}},
    ).raise_for_status()
    before = portal.get(url, headers=owner).raise_for_status().json()
    assert before["offers"]["sandbox"]["auto_department"] == "old-warehouse"
    preview = (
        portal.get(
            "/api/workspace/units/old-warehouse/lifecycle-preview",
            headers=admin,
            params={"destination": "new-warehouse"},
        )
        .raise_for_status()
        .json()
    )
    assert preview["impacts"]["products"] == preview["impacts"]["review_routes"] == 1
    result = portal.post(
        "/api/workspace/units/old-warehouse/transfer",
        headers=admin,
        json={"destination": "new-warehouse"},
    )
    assert result.status_code == 200 and result.json()["removed"]
    after = portal.get(url, headers=owner).raise_for_status().json()
    assert after["offers"]["sandbox"]["auto_department"] == "new-warehouse"
    assert "production" not in after["offers"]
    portal.put(
        url,
        headers=owner,
        params={"revision": after["revision"]},
        json={**FORM, "offers": {"sandbox": {"route": "provider", "auto_department": None}}},
    ).raise_for_status()
    assert (
        "auto_department"
        not in portal.get(url, headers=owner).raise_for_status().json()["offers"]["sandbox"]
    )


def test_token_rollout_blocks_new_caps_and_freezes_existing_writes(portal, monkeypatch):
    """移行前には上限を保存せず、移行後に設定した上限は書込停止後も読み戻して適用する。"""
    monkeypatch.setattr(scoped_release, "local_demo", lambda: False)
    owner, user = (headers(portal, role) for role in ("provider", "consumer"))
    config = {**FORM, "offers": {"sandbox": {"route": "auto", "token_lifetime_minutes": 3}}}
    first = portal.post("/api/apis", headers=owner, json=config)
    assert first.status_code == 503 and "互換版の確認後" in first.json()["detail"]
    monkeypatch.setattr(scoped_release, "local_demo", lambda: True)
    url, key = product(portal, owner, config)
    result = (
        portal.post(
            url + "/requests",
            headers=user,
            json={"environment": "sandbox", "project": "finance", "reason": "合成棚卸し"},
        )
        .raise_for_status()
        .json()
    )
    assert result["status"] == "approved"
    start, delta = int(time()), 0
    monkeypatch.setattr(credential_policy, "clock", lambda: start + delta)
    data = {
        "name": "移行後の合成認証",
        "mode": "bearer",
        "kind": "personal",
        "project": "finance",
        "api_ids": [key],
    }
    token = portal.post("/api/credentials", headers=user, json=data).raise_for_status().json()
    auth = {"Authorization": "Bearer " + token["access_token"]}
    monkeypatch.setattr(scoped_release, "local_demo", lambda: False)
    detail = portal.get(url, headers=owner).raise_for_status().json()
    changed = {**FORM, "offers": {"sandbox": {"route": "auto", "token_lifetime_minutes": 4}}}
    preview = portal.post(
        url + "/change-preview", headers=owner, params={"revision": detail["revision"]}, json=changed
    )
    response = portal.put(url, headers=owner, params={"revision": detail["revision"]}, json=changed)
    assert preview.status_code == response.status_code == 503
    latest = portal.get(url, headers=owner).raise_for_status().json()
    assert latest["offers"] == detail["offers"] and latest["revision"] == detail["revision"]
    delta = 180
    assert (
        portal.get("/api/invoke/" + FORM["slug"] + "/sandbox/finance/items", headers=auth).status_code
        == 401
    )


def test_environment_department_is_stored_with_safe_manual_fallback(portal):
    """旧版の経路評価に渡しても、環境の部署条件を無条件自動や商品共通判定として保存しない。"""
    admin, owner = (headers(portal, role) for role in ("admin", "provider"))
    department(portal, admin, "warehouse")
    config = {
        **FORM,
        "offers": {
            "sandbox": {"route": "auto", "auto_department": "warehouse"},
            "production": {"route": "legacy", "auto_department": "warehouse"},
        },
    }
    url, _ = product(portal, owner, config)
    stored = portal.get(url, headers=owner).raise_for_status().json()["offers"]
    assert all(
        offer["route"] == "provider" and offer["auto_department"] == "warehouse"
        for offer in stored.values()
    )
