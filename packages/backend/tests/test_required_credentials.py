"""利用者が選ぶ認証方式・利用範囲・期限を、発行、更新、失効の公開手順で検証する。"""

import pytest

from tests.support.catalog import approved, headers


@pytest.mark.parametrize(
    "mode, kind, explicit_assets",
    [
        pytest.param(
            "bearer",
            "personal",
            False,
            id="bearer-all",
            marks=pytest.mark.case_detail("本人の短期Bearerで承認済みAPI全体を呼べる"),
        ),
        pytest.param(
            "bearer",
            "shared",
            True,
            id="bearer-project",
            marks=pytest.mark.case_detail("共有の短期Bearerを指定のAPIで利用できる"),
        ),
        pytest.param(
            "app",
            "personal",
            True,
            id="app-personal",
            marks=pytest.mark.case_detail("アプリと本人の資格で指定のAPIを利用できる"),
        ),
        pytest.param(
            "app",
            "shared",
            True,
            id="app-for-members",
            marks=pytest.mark.case_detail("共有アプリで指定したメンバーが承認済み操作を利用できる"),
        ),
        pytest.param(
            "system",
            "shared",
            False,
            id="system-project",
            marks=pytest.mark.case_detail(
                "プロジェクトのリーダーがシステム認証を発行し、利用者のログインなしで交換できる"
            ),
        ),
    ],
)
def test_issue_use_and_retire_credentials(portal, mode, kind, explicit_assets):
    """認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    asset_id, _, invoke_url = approved(portal, owner, user)
    subject = portal.get("/api/me", headers=user).json()["subject"]
    assigned = portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": subject, "unit_id": "finance", "leader": True},
    )
    assert assigned.status_code == 200
    credential = {
        "project": "finance",
        "name": "月次確認",
        "kind": kind,
        "mode": mode,
        "ttl_minutes": 12,
        "refresh_minutes": 4,
    }
    if explicit_assets:
        credential["api_ids"] = [asset_id]
    if mode == "app":
        options = portal.get(
            "/api/credentials/options", headers=user, params={"project": "finance"}
        ).json()
        asset = next(a for a in options["assets"] if a["id"] == asset_id)
        credential["operations"] = {asset_id: asset["operations"]}
        credential["users"] = [subject]
    issued = portal.post("/api/credentials", headers=user, json=credential)
    assert issued.status_code == 201
    item = issued.json()
    key_id = item["id"]
    assert item["project"] == "finance" and item["kind"] == kind and item["mode"] == mode
    if mode == "bearer":
        token = item
    else:
        exchange = {"client_id": item["client_id"], "client_secret": item["client_secret"]}
        exchange_headers = user if mode == "app" else {}
        token_result = portal.post("/api/auth/token", headers=exchange_headers, json=exchange)
        assert token_result.status_code == 200
        token = token_result.json()
    assert token["token_type"] == "Bearer" and 0 < token["expires_in"] <= 720
    assert 0 < token["refresh_after"] <= 240 and token["refresh_at"] < token["expires_at"]
    assert (
        portal.get(invoke_url, headers={"Authorization": f"Bearer {token['access_token']}"}).status_code
        == 200
    )
    if mode in ("app", "system"):
        rotated = portal.post(f"/api/credentials/{key_id}/rotate", headers=user)
        assert rotated.status_code == 200
        assert rotated.json()["client_secret"] != item["client_secret"]
        updated_token = portal.post("/api/auth/token", headers=exchange_headers, json=rotated.json())
        assert updated_token.status_code == 200 and updated_token.json()["access_token"]
    retired = portal.delete(f"/api/keys/{key_id}", headers=user)
    assert retired.status_code == 200 and retired.json()["revoked"]
    keys = portal.get("/api/keys", headers=user).json()
    assert any(key["id"] == key_id and key["revoked"] for key in keys)


def test_choose_shortest_scope_limit(portal):
    """提供APIと利用プロジェクトの両方で有効期間を制限したとき、短い方の上限が発行条件に反映される。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    asset_id, _, _ = approved(portal, owner, user)
    for scope, key, minutes, actor in (("units", "finance", 30, admin), ("apis", asset_id, 9, owner)):
        configured = portal.put(
            f"/api/credential-limits/{scope}/{key}", headers=actor, json={"max_minutes": minutes}
        )
        assert configured.status_code == 200 and configured.json()["max_minutes"] == minutes
    options = portal.get("/api/credentials/options", headers=user, params={"project": "finance"}).json()
    asset = next(a for a in options["assets"] if a["id"] == asset_id)
    assert asset["max_minutes"] == 9
    draft = {
        "project": "finance",
        "name": "照会",
        "mode": "bearer",
        "kind": "personal",
        "api_ids": [asset_id],
        "ttl_minutes": 9,
        "refresh_minutes": 6,
    }
    issued = portal.post("/api/credentials", headers=user, json=draft)
    assert issued.status_code == 201 and issued.json()["expires_in"] <= 540


@pytest.mark.parametrize(
    "edits",
    [
        pytest.param(
            {"refresh_minutes": 11},
            id="refresh-after-expiry",
            marks=pytest.mark.case_detail("有効期間後の時刻を更新開始に選べない"),
        ),
        pytest.param(
            {"api_ids": ["retired-product"]},
            id="retired-product",
            marks=pytest.mark.case_detail("既に提供終了したAPIを対象として発行しない"),
        ),
        pytest.param(
            {"operations": {"available": ["GET /removed"]}},
            id="removed-operation",
            marks=pytest.mark.case_detail("APIに存在しない操作は選んで発行できない"),
        ),
        pytest.param(
            {"users": ["former-member"]},
            id="departed-member",
            marks=pytest.mark.case_detail(
                "プロジェクトに所属しない利用者を対象にしたアプリ設定を保存しない"
            ),
        ),
    ],
)
def test_invalid_issuance_keeps_project_credentials(portal, edits):
    """発行条件に一致しない設定で認証情報を発行できず、既存の認証情報一覧を維持する。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    asset_id, _, _ = approved(portal, owner, user)
    subject = portal.get("/api/me", headers=user).json()["subject"]
    assert (
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": "finance", "leader": True},
        ).status_code
        == 200
    )
    before = portal.get("/api/keys", headers=user).json()
    draft = {
        "project": "finance",
        "name": "月末集計",
        "mode": "app",
        "kind": "shared",
        "api_ids": [asset_id],
        "ttl_minutes": 10,
        "refresh_minutes": 5,
        **edits,
    }
    if "operations" in edits:
        draft["operations"] = {asset_id: edits["operations"]["available"]}
    denied = portal.post("/api/credentials", headers=user, json=draft)
    assert denied.status_code in (403, 422) and denied.json()["detail"]
    assert portal.get("/api/keys", headers=user).json() == before


def test_portal_bearer_refresh_and_scope_after_renewal(portal):
    """短期Bearerをポータルで更新しても認証情報は増えず、指定のAPIと有効期間を維持する。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    asset_id, _, invoke_url = approved(portal, owner, user)
    draft = {
        "project": "finance",
        "name": "日報",
        "mode": "bearer",
        "kind": "personal",
        "api_ids": [asset_id],
        "ttl_minutes": 8,
        "refresh_minutes": 2,
    }
    issued = portal.post("/api/credentials", headers=user, json=draft)
    assert issued.status_code == 201
    credential_id = issued.json()["id"]
    refreshed = portal.post(f"/api/credentials/{credential_id}/token", headers=user)
    assert refreshed.status_code == 200
    token = refreshed.json()
    assert token["token_type"] == "Bearer" and 0 < token["expires_in"] <= 480
    assert 0 < token["refresh_after"] <= 120
    call = portal.get(invoke_url, headers={"Authorization": f"Bearer {token['access_token']}"})
    assert call.status_code == 200
    listing = portal.get("/api/keys", headers=user).json()
    assert [key["id"] for key in listing if key["name"] == "日報"] == [credential_id]


def test_project_with_no_approvals_can_see_empty_options(portal):
    """新設プロジェクトのメンバーには本人が選べる認証情報と、承認待ちで空の対象API一覧を示す。"""
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    subject = portal.get("/api/me", headers=user).json()["subject"]
    assert (
        portal.put(
            "/api/workspace/units/new-team", headers=admin, json={"kind": "project", "name": "新事業"}
        ).status_code
        == 200
    )
    for leader in (False, True):
        assigned = portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": "new-team", "leader": leader},
        )
        assert assigned.status_code == 200
        options = portal.get(
            "/api/credentials/options", headers=user, params={"project": "new-team"}
        ).json()
        assert options["assets"] == [] and options["may_manage"] is leader
        assert any(member["subject"] == subject for member in options["members"])


@pytest.mark.parametrize(
    "kind, selected",
    [
        pytest.param(
            "shared",
            False,
            id="all-approved",
            marks=pytest.mark.case_detail("共有キーでプロジェクトの承認済みAPI全体を選べる"),
        ),
        pytest.param(
            "personal",
            True,
            id="specific-api",
            marks=pytest.mark.case_detail("本人限定キーで指定したAPIを選べる"),
        ),
    ],
)
def test_legacy_credential_inventory_and_independent_revocation(portal, kind, selected):
    """従来キーを複数発行し、一つを失効させても同じプロジェクトの別のキーで利用を続けられる。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    asset_id, _, invoke_url = approved(portal, owner, user)
    available = portal.get("/api/key-assets", headers=user)
    assert available.status_code == 200 and any(asset["id"] == asset_id for asset in available.json())
    payload = {"project": "finance", "kind": kind, "api_ids": [asset_id] if selected else []}
    issued = []
    for name in ("経理01", "経理02"):
        response = portal.post("/api/keys", headers=user, json={**payload, "name": name})
        assert response.status_code == 201
        issued.append(response.json())
    first, second = issued
    assert first["id"] != second["id"] and first["secret"] != second["secret"]
    assert portal.delete(f"/api/keys/{first['id']}", headers=user).json()["revoked"]
    keys = {item["id"]: item for item in portal.get("/api/keys", headers=user).json()}
    assert keys[first["id"]]["revoked"] and not keys[second["id"]]["revoked"]
    assert keys[second["id"]]["api_ids"] == payload["api_ids"]
    caller = {"Authorization": f"Bearer {second['secret']}"}
    if kind == "personal":
        caller = {**user, "X-API-Key": second["secret"]}
    assert portal.get(invoke_url, headers=caller).status_code == 200


def test_shortened_api_limit_requires_shorter_credential(portal):
    """提供者が対象APIの有効期間を縮めると、長すぎる発行条件を拒み、新しい上限以内の発行を許可する。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    asset_id, _, _ = approved(portal, owner, user)
    configured = portal.put(
        f"/api/credential-limits/apis/{asset_id}", headers=owner, json={"max_minutes": 4}
    )
    assert configured.status_code == 200 and configured.json()["max_minutes"] == 4
    draft = {
        "project": "finance",
        "name": "短期照会",
        "kind": "personal",
        "mode": "bearer",
        "ttl_minutes": 5,
        "refresh_minutes": 2,
        "api_ids": [asset_id],
    }
    old = portal.post("/api/credentials", headers=user, json=draft)
    assert old.status_code == 422 and old.json()["detail"]
    accepted = portal.post("/api/credentials", headers=user, json={**draft, "ttl_minutes": 4})
    assert accepted.status_code == 201 and 0 < accepted.json()["expires_in"] <= 240


def test_revoked_grant_applies_to_refreshed_bearer(portal):
    """承認されたAPIを呼び出せた本人も、権利の取消後はトークンを更新してもそのAPIを実行できない。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    asset_id, _, invoke_url = approved(portal, owner, user)
    issued = portal.post(
        "/api/credentials",
        headers=user,
        json={
            "mode": "bearer",
            "kind": "personal",
            "project": "finance",
            "name": "集計",
            "api_ids": [asset_id],
        },
    )
    assert issued.status_code == 201
    caller = {"Authorization": f"Bearer {issued.json()['access_token']}"}
    assert portal.get(invoke_url, headers=caller).status_code == 200
    own = portal.get("/api/requests", headers=user, params={"asset_id": asset_id}).json()
    approved_right = next(r for r in own if r["project"] == "finance" and r["status"] == "approved")
    revoked = portal.post(
        f"/api/requests/{approved_right['id']}",
        headers=owner,
        json={"revision": approved_right["revision"], "action": "revoke", "reason": "利用終了"},
    )
    assert revoked.status_code == 200 and revoked.json()["status"] == "revoked"
    assert portal.get(invoke_url, headers=caller).status_code == 403
    refreshed = portal.post(f"/api/credentials/{issued.json()['id']}/token", headers=user)
    assert refreshed.status_code == 200
    renewed = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    assert portal.get(invoke_url, headers=renewed).status_code == 403


@pytest.mark.parametrize(
    "specify_type",
    [
        pytest.param(
            False,
            id="default-token-type",
            marks=pytest.mark.case_detail("希望するトークン種別を省略して短期Bearerを取得する"),
        ),
        pytest.param(
            True,
            id="explicit-token-type",
            marks=pytest.mark.case_detail(
                "アクセストークンを指定してOAuth交換したあとも直前のトークンを利用できる"
            ),
        ),
    ],
)
def test_oauth_exchange_keeps_original_token_valid(portal, specify_type):
    """API Docsで本人のログインを短期Bearerに交換し、元の期限までは直前のトークンでも呼び出せる。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    asset_id, _, invoke_url = approved(portal, owner, user)
    issued = portal.post(
        "/api/credentials",
        headers=user,
        json={
            "name": "Docsから照会",
            "kind": "personal",
            "mode": "bearer",
            "project": "finance",
            "api_ids": [asset_id],
        },
    )
    assert issued.status_code == 201
    credential = issued.json()
    token_type = "urn:ietf:params:oauth:token-type:access_token"
    form = {
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token_type": token_type,
        "subject_token": user["Authorization"].removeprefix("Bearer "),
    }
    if specify_type:
        form["requested_token_type"] = token_type
    exchanged = portal.post(f"/api/credentials/{credential['id']}/token-exchange", data=form)
    assert exchanged.status_code == 200
    result = exchanged.json()
    assert result["issued_token_type"] == token_type and result["token_type"] == "Bearer"
    import jwt
    from app.core.access_token import signer
    from app.core.auth import identify

    session = identify(form["subject_token"]).trace_id
    for access_token in (credential["access_token"], result["access_token"]):
        assert (
            jwt.decode(
                access_token[4:],
                signer(),
                algorithms=["HS256"],
                audience="tsugite-invoke",
                options={"verify_exp": False, "verify_iat": False},
            )["origin_jti"]
            == session
        )
        invoked = portal.get(invoke_url, headers={"Authorization": f"Bearer {access_token}"})
        assert invoked.status_code == 200 and invoked.headers["x-request-id"]


def test_whole_project_and_individual_inventories(portal):
    """個人と共有の両方で認証情報を発行すると、共有のメンバーと本人がそれぞれの範囲を確認できる。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    asset_id, _, _ = approved(portal, owner, user)
    subject = portal.get("/api/me", headers=owner).json()["subject"]
    assert (
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": "finance", "leader": True},
        ).status_code
        == 200
    )
    keys = {}
    for kind in ("shared", "personal"):
        created = portal.post(
            "/api/keys",
            headers=user,
            json={"name": kind, "project": "finance", "kind": kind, "api_ids": [asset_id]},
        )
        assert created.status_code == 201
        keys[kind] = created.json()["id"]
    own = portal.get("/api/keys", headers=user).json()
    assert set(keys.values()) <= {key["id"] for key in own}
    inventory = portal.get("/api/keys", headers=owner).json()
    assert any(k["id"] == keys["shared"] and k["kind"] == "shared" for k in inventory)


def test_shorter_project_cap_rejects_invalid_refresh(portal):
    """組織で定めた上限を守って発行し、更新開始時刻は指定した有効期間の中に限定する。"""
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    asset_id, _, _ = approved(portal, owner, user)
    assert (
        portal.put(
            "/api/credential-limits/units/finance", headers=admin, json={"max_minutes": 1}
        ).status_code
        == 200
    )
    body = {
        "mode": "bearer",
        "kind": "personal",
        "project": "finance",
        "name": "短時間処理",
        "api_ids": [asset_id],
        "ttl_minutes": 1,
    }
    refused = portal.post("/api/credentials", headers=user, json={**body, "refresh_minutes": 2})
    assert refused.status_code == 422
    issued = portal.post("/api/credentials", headers=user, json=body)
    assert issued.status_code == 201
    assert 0 < issued.json()["expires_in"] <= 60 and 0 < issued.json()["refresh_after"] <= 60


def test_project_leader_takes_over_shared_system_credential(portal):
    """後任のプロジェクトリーダーは共有システム認証のシークレットを更新し、同じ資格名で継続運用できる。"""
    admin = headers(portal, "admin")
    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    asset_id, _, invoke_url = approved(portal, owner, user)
    subjects = {}
    for persona, actor in (("outgoing", user), ("incoming", owner)):
        subjects[persona] = portal.get("/api/me", headers=actor).json()["subject"]
    for name, leader in (("outgoing", True), ("incoming", False)):
        assert (
            portal.put(
                "/api/workspace/memberships",
                headers=admin,
                json={"subject": subjects[name], "unit_id": "finance", "leader": leader},
            ).status_code
            == 200
        )
    issued = portal.post(
        "/api/credentials",
        headers=user,
        json={
            "project": "finance",
            "kind": "shared",
            "mode": "system",
            "name": "月次バッチ",
            "api_ids": [asset_id],
        },
    )
    assert issued.status_code == 201
    for name, leader in (("incoming", True), ("outgoing", False)):
        assert (
            portal.put(
                "/api/workspace/memberships",
                headers=admin,
                json={"subject": subjects[name], "unit_id": "finance", "leader": leader},
            ).status_code
            == 200
        )
    key_id = issued.json()["id"]
    rotated = portal.post(f"/api/credentials/{key_id}/rotate", headers=owner)
    assert rotated.status_code == 200
    assert rotated.json()["client_secret"] != issued.json()["client_secret"]
    token = portal.post("/api/auth/token", json=rotated.json())
    assert token.status_code == 200
    assert (
        portal.get(
            invoke_url, headers={"Authorization": f"Bearer {token.json()['access_token']}"}
        ).status_code
        == 200
    )
    current = portal.get("/api/keys", headers=owner).json()
    assert [(k["id"], k["name"]) for k in current if k["id"] == key_id] == [(key_id, "月次バッチ")]


def test_retired_key_and_missing_key_do_not_change_other_issuances(portal):
    """削除済みまたは存在しない認証情報の操作を再試行しても、同じプロジェクトの有効なキーを維持する。"""
    user = headers(portal, "consumer")
    ids = []
    for name in ("旧担当", "新担当"):
        issued = portal.post(
            "/api/keys", headers=user, json={"kind": "personal", "project": "finance", "name": name}
        )
        assert issued.status_code == 201
        ids.append(issued.json()["id"])
    assert portal.delete(f"/api/keys/{ids[0]}", headers=user).json()["revoked"]
    rerun = portal.delete(f"/api/keys/{ids[0]}", headers=user)
    assert rerun.status_code in (200, 404)
    missing = portal.delete("/api/keys/removed-before-this-request", headers=user)
    assert missing.status_code == 404 and missing.json()["detail"]
    known = {row["id"]: row for row in portal.get("/api/keys", headers=user).json()}
    assert known[ids[0]]["revoked"] and not known[ids[1]]["revoked"]


@pytest.mark.parametrize(
    "field, value",
    [
        pytest.param(
            "grant_type",
            "authorization_code",
            id="different-grant",
            marks=pytest.mark.case_detail("トークン交換以外の方式は入力エラーとして返す"),
        ),
        pytest.param(
            "subject_token_type",
            "urn:ietf:params:oauth:token-type:id_token",
            id="id-token-kind",
            marks=pytest.mark.case_detail("交換元の種類にIDトークンを選んだフォームを拒否する"),
        ),
        pytest.param(
            "requested_token_type",
            "urn:ietf:params:oauth:token-type:refresh_token",
            id="unsupported-result",
            marks=pytest.mark.case_detail("アクセストークン以外の応答種別を指定したフォームを拒否する"),
        ),
    ],
)
def test_oauth_exchange_form_accepts_only_documented_token_types(portal, field, value):
    """API Docsの交換フォームで未対応の方式や種別を指定したとき、短期トークンを発行しない。"""
    user = headers(portal, "consumer")
    issued = portal.post(
        "/api/credentials",
        headers=user,
        json={"name": "操作確認用", "mode": "bearer", "kind": "personal", "project": "finance"},
    )
    assert issued.status_code == 201
    token_type = "urn:ietf:params:oauth:token-type:access_token"
    form = {
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token_type": token_type,
        "subject_token": user["Authorization"].removeprefix("Bearer "),
        "requested_token_type": token_type,
    }
    exchange = f"/api/credentials/{issued.json()['id']}/token-exchange"
    invalid = portal.post(exchange, data={**form, field: value})
    expected_error = "unsupported_grant_type" if field == "grant_type" else "invalid_request"
    assert invalid.status_code == 400
    assert invalid.json()["error"] == expected_error and invalid.json()["error_description"]
    assert "access_token" not in invalid.json()
    corrected = portal.post(exchange, data=form)
    assert corrected.status_code == 200 and corrected.json()["issued_token_type"] == token_type


def test_personal_bearer_has_no_client_secret_to_rotate(portal):
    """短期Bearer方式には更新するクライアントシークレットがなく、本人はポータルからトークンを更新できる。"""
    user = headers(portal, "consumer")
    result = portal.post(
        "/api/credentials",
        headers=user,
        json={"kind": "personal", "mode": "bearer", "name": "確認", "project": "finance"},
    )
    assert result.status_code == 201
    item = result.json()
    assert "client_secret" not in item and "client_id" not in item
    rotated = portal.post(f"/api/credentials/{item['id']}/rotate", headers=user)
    assert 400 <= rotated.status_code < 500 and "client_secret" not in rotated.json()
    token = portal.post(f"/api/credentials/{item['id']}/token", headers=user)
    assert token.status_code == 200 and token.json()["token_type"] == "Bearer"


def test_project_system_credential_cannot_be_rotated_after_retirement(portal):
    """リーダーがシステム認証を失効させた後はシークレットを再発行できず、一覧でも失効状態を保つ。"""
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    subject = portal.get("/api/me", headers=user).json()["subject"]
    assert (
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"unit_id": "finance", "subject": subject, "leader": True},
        ).status_code
        == 200
    )
    issue = portal.post(
        "/api/credentials",
        headers=user,
        json={"kind": "shared", "mode": "system", "name": "終了済みバッチ", "project": "finance"},
    )
    assert issue.status_code == 201
    key_id = issue.json()["id"]
    removed = portal.delete(f"/api/keys/{key_id}", headers=user)
    assert removed.status_code == 200 and removed.json()["revoked"]
    rotated = portal.post(f"/api/credentials/{key_id}/rotate", headers=user)
    assert rotated.status_code in (403, 404) and "client_secret" not in rotated.json()
    keys = portal.get("/api/keys", headers=user).json()
    assert any(key["id"] == key_id and key["revoked"] for key in keys)


def test_credential_options_batch_approved_product_limits(portal, record_property):
    """承認済み商品が増えても発行条件の照会回数を増やさず、上限と閲覧範囲を保つ。"""
    from sqlalchemy import event
    from tsugite_db.session import engine

    from tests.support.catalog import FORM, publish_asset

    owner = headers(portal, "provider")
    user = headers(portal, "consumer")
    endpoint = "/api/credentials/options"
    assert portal.get(endpoint, headers=user, params={"project": "supply"}).status_code == 403

    def register(slug, limit, *, published):
        product = (
            portal.post("/api/apis", headers=owner, json={**FORM, "slug": slug})
            .raise_for_status()
            .json()["id"]
        )
        if published:
            publish_asset(portal, "/api/apis/" + product, owner).raise_for_status()
        portal.put(
            f"/api/credential-limits/apis/{product}",
            headers=owner,
            json={"max_minutes": limit},
        ).raise_for_status()
        return product

    unapproved = register("options-visible", 3, published=True)
    draft = register("options-draft", 2, published=False)
    assets, counts = {}, []
    database = engine()
    selects = []

    def observe(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith("SELECT"):
            selects.append(statement)

    for product_count in (1, 8):
        for index in range(len(assets), product_count):
            asset_id, _, _ = approved(portal, owner, user, slug=f"options-approved-{index}")
            limit = 9 + index
            portal.put(
                f"/api/credential-limits/apis/{asset_id}", headers=owner, json={"max_minutes": limit}
            ).raise_for_status()
            assets[asset_id] = limit
        selects.clear()
        event.listen(database, "before_cursor_execute", observe)
        try:
            result = portal.get(endpoint, headers=user, params={"project": "finance"})
        finally:
            event.remove(database, "before_cursor_execute", observe)
        options = result.raise_for_status().json()
        visible = {row["id"]: row for row in options["assets"]}
        assert set(visible) == {unapproved, *assets} and draft not in visible
        assert {key: row["max_minutes"] for key, row in visible.items()} == {unapproved: 3, **assets}
        assert all(row["operations"] == ["GET /items"] for row in visible.values())
        assert options["max_minutes"] == 9
        counts.append(len(selects))
        record_property(
            "measurement",
            f"承認済み商品{product_count}件、SELECT {len(selects)}回、プロジェクト上限9分",
        )
    assert counts[0] == counts[1], f"[credential-options-query-count] SELECT回数 {counts}"
