"""条件を満たさないアクセストークンを401で拒否する。"""

from time import time
from types import SimpleNamespace

import jwt
import pytest
from app.core import auth
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException


@pytest.fixture
def signer(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(auth, "local_demo", lambda: False)
    monkeypatch.setattr(
        auth,
        "settings",
        lambda: {
            "issuer": "https://test.invalid/pool",
            "portal_client": "ui",
            "machine_projects": [{"client": "batch", "project": "finance"}],
        },
    )
    monkeypatch.setattr(
        auth,
        "keyset",
        lambda issuer: SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=key.public_key())
        ),
    )

    def issue(**overrides):
        claims = {
            "iss": "https://test.invalid/pool",
            "sub": "user-id",
            "exp": int(time()) + 120,
            "client_id": "ui",
            "token_use": "access",
            "cognito:groups": ["use-finance"],
        }
        return jwt.encode({**claims, **overrides}, key, algorithm="RS256")

    return issue


@pytest.mark.parametrize(
    "bad",
    [
        pytest.param(
            {"issuer": "ignored", "iss": "https://other.invalid"},
            id="bad0",
            marks=pytest.mark.case_detail("発行元が設定値と異なる"),
        ),
        pytest.param(
            {"token_use": "id"}, id="bad1", marks=pytest.mark.case_detail("IDトークンを送った場合")
        ),
        pytest.param(
            {"client_id": "other"},
            id="bad2",
            marks=pytest.mark.case_detail("未登録クライアントから送信"),
        ),
        pytest.param({"exp": 0}, id="bad3", marks=pytest.mark.case_detail("有効期限を過ぎている")),
        pytest.param(
            {"client_id": "batch", "scope": "openid"},
            id="bad4",
            marks=pytest.mark.case_detail("システム用トークンに呼び出しスコープがない"),
        ),
    ],
)
def test_invalid_token(signer, bad):
    """条件を満たさないアクセストークンを401で拒否する"""
    with pytest.raises(HTTPException) as exc:
        auth.identify(signer(**bad))
    assert exc.value.status_code == 401


def test_people_and_machines(signer):
    """人とシステムを識別し、システムのポータル利用を拒否する"""
    human = auth.identify(signer())
    assert human.projects == {"finance"} and not human.machine
    machine = auth.identify(signer(client_id="batch", scope="hub/invoke"))
    assert machine.machine and machine.subject == "batch" and machine.projects == {"finance"}
    with pytest.raises(HTTPException) as exc:
        auth.human(machine)
    assert exc.value.status_code == 403


@pytest.mark.parametrize(
    "direct_headers",
    [
        pytest.param({}, id="missing", marks=pytest.mark.case_detail("入口ヘッダーがない場合は403")),
        pytest.param(
            {"x-tsugite-origin": "incorrect"},
            id="incorrect",
            marks=pytest.mark.case_detail("入口ヘッダーが一致しない場合は403"),
        ),
    ],
)
def test_portal_origin_with_valid_access_token(portal, signer, monkeypatch, direct_headers):
    """署名が有効な同じ利用者トークンで、正規入口の本人照会は成功し、直接の本人照会は403になる。"""
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "portal-api")
    monkeypatch.setenv("ORIGIN_SECRET", "fixture-origin")
    from app.core.browser_session import COOKIE, binding

    monkeypatch.setenv("TOKEN_SIGNING_KEY", "fixture-binding-key")
    access = signer()
    token = {"Authorization": "Bearer " + access, "Cookie": COOKIE + "=" + binding(access)}
    allowed = portal.get("/api/me", headers={**token, "x-tsugite-origin": "fixture-origin"})
    assert allowed.status_code == 200 and allowed.json()["subject"] == "user-id"
    denied = portal.get("/api/me", headers={**token, **direct_headers})
    assert denied.status_code == 403 and denied.json() == {"detail": "入口を確認してください"}


def test_verified_session_logs_survive_refresh(portal, signer, monkeypatch, record_property):
    """更新前後の署名済みJWTで同じセッションを記録し、別ログイン・無効なJWT・外部ヘッダーと区別する。"""
    import json
    from unittest.mock import Mock

    from app.core.diagnostics import logger

    sink = Mock(level=0)
    monkeypatch.setattr(logger, "handlers", [sink])
    for session, token_id in (("one", "first"), ("one", "refreshed"), ("two", "second-login")):
        token = signer(origin_jti=session, jti=token_id)
        response = portal.get(
            "/api/me", headers={"Authorization": "Bearer " + token, "x-tsugite-trace-id": "forged"}
        )
        assert response.status_code == 200
        entry = json.loads(sink.handle.call_args.args[0].getMessage())
        assert (entry["trace_id"], entry["user_id"]) == (session, "user-id")
        assert token not in str(entry)
        record_property(
            "measurement",
            json.dumps(
                {k: entry[k] for k in ("resource", "status", "trace_id", "user_id", "request_id")}
            ),
        )
    for method, path, options, status in (
        ("GET", "/api/config", {}, 200),
        ("POST", "/api/chat", {"content": "{", "headers": {"Content-Type": "application/json"}}, 422),
    ):
        options.setdefault("headers", {})["Authorization"] = "Bearer " + signer(origin_jti="one")
        assert portal.request(method, path, **options).status_code == status
        entry = json.loads(sink.handle.call_args.args[0].getMessage())
        assert (entry["trace_id"], entry["user_id"]) == ("one", "user-id")
    token = signer(origin_jti="unverified", token_use="id")
    assert portal.get("/api/me", headers={"Authorization": "Bearer " + token}).status_code == 401
    entry = json.loads(sink.handle.call_args.args[0].getMessage())
    assert entry["user_id"] is None and entry["trace_id"] == entry["request_id"]


def test_browser_session_lifecycle(portal, signer, monkeypatch, record_property):
    """更新資格で画面セッションを開き、本人照会・更新・発行・交換で同じブラウザーの証明を要求する。"""
    from unittest.mock import Mock

    from app.apis.organization import browser_session as api
    from app.core.browser_session import COOKIE

    monkeypatch.setenv("TSUGITE_DEMO", "0")
    monkeypatch.setattr(api, "settings", lambda: {"portal_client": "ui"})
    session = Mock()
    access = signer(jti="verified")
    session.initiate_auth.return_value = {"AuthenticationResult": {"AccessToken": access}}
    monkeypatch.setattr(api.boto3, "client", lambda name: session)
    opened = portal.post("/api/auth/session", headers={"Authorization": "Refresh fixture-refresh"})
    assert opened.status_code == 200
    session.initiate_auth.assert_called_once_with(
        ClientId="ui", AuthFlow="REFRESH_TOKEN_AUTH", AuthParameters={"REFRESH_TOKEN": "fixture-refresh"}
    )
    assert opened.json() == {"access_token": access}
    cookie = opened.headers["set-cookie"]
    assert all(value in cookie for value in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"))
    assert "Domain=" not in cookie and "no-store" in opened.headers["cache-control"]
    token = {"Authorization": "Bearer " + access}
    authorized = dict(token, Cookie=COOKIE + "=" + opened.cookies[COOKIE])
    assert portal.get("/api/me", headers=authorized).status_code == 200
    assert portal.get("/api/me", headers=token).status_code == 401
    assert (
        portal.get(
            "/api/me", headers=dict(authorized, Authorization="Bearer " + signer(jti="other"))
        ).status_code
        == 401
    )
    assert (
        portal.patch(
            "/api/me/profile", headers=token, json={"revision": 1, "display_name": "利用者"}
        ).status_code
        == 401
    )
    assert (
        portal.post(
            "/api/credentials",
            headers=token,
            json={"project": "finance", "name": "試験", "kind": "personal", "mode": "bearer"},
        ).status_code
        == 401
    )
    exchange = portal.post(
        "/api/credentials/example/token-exchange",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "subject_token": access,
        },
    )
    assert exchange.status_code == 401 and exchange.json()["error"] == "invalid_grant"
    assert portal.post("/api/auth/session", headers=token).status_code == 401
    session.initiate_auth.assert_called_once()
    closed = portal.delete("/api/auth/session")
    assert closed.is_success and "Max-Age=0" in closed.headers["set-cookie"]
    record_property(
        "measurement",
        "正規の本人照会200、Cookieなしの本人照会・プロフィール更新・認証情報発行・交換401、別セッション401、終了時Cookie失効",
    )


@pytest.mark.parametrize(
    ("error", "status"),
    [
        pytest.param(
            "NotAuthorizedException",
            401,
            id="expired",
            marks=pytest.mark.case_detail("失効した更新資格を拒否する。"),
        ),
        pytest.param(
            "TooManyRequestsException",
            503,
            id="unavailable",
            marks=pytest.mark.case_detail("認証サービスの利用制限を一時障害として返す。"),
        ),
    ],
)
def test_refresh_denial_never_opens_session(portal, monkeypatch, error, status):
    """更新資格の失効または認証サービスの障害時にはCookieもアクセストークンも発行しない。"""
    from unittest.mock import Mock

    from app.apis.organization import browser_session as api
    from botocore.exceptions import ClientError

    monkeypatch.setenv("TSUGITE_DEMO", "0")
    monkeypatch.setattr(api, "settings", lambda: {"portal_client": "ui"})
    idp = Mock()
    idp.initiate_auth.side_effect = ClientError({"Error": {"Code": error}}, "InitiateAuth")
    monkeypatch.setattr(api.boto3, "client", lambda service: idp)
    result = portal.post("/api/auth/session", headers={"Authorization": "Refresh fixture-refresh"})
    assert result.status_code == status and set(result.json()) == {"detail"}
    assert "set-cookie" not in result.headers and result.headers["cache-control"] == "no-store"


def test_browser_selected_legacy_key(portal, request, monkeypatch, record_property):
    """同じ承認済みの従来キーについて、画面のID指定と外部クライアントの秘密値を検証する。"""
    from app.core.browser_session import COOKIE, binding

    from tests.support.catalog import approved, headers

    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    _, _, path = approved(portal, owner, user)
    key = (
        portal.post(
            "/api/keys",
            headers=user,
            json={"project": "finance", "name": "本人用", "kind": "personal", "api_ids": []},
        )
        .raise_for_status()
        .json()
    )
    from app.core import workspace

    bindings = workspace.targets()
    monkeypatch.setattr(workspace, "targets", lambda: bindings)
    sign = request.getfixturevalue("signer")
    access = sign(sub="consumer")
    monkeypatch.setenv("TSUGITE_DEMO", "0")
    token = {"Authorization": "Bearer " + access}
    selected = {**token, "X-Tsugite-Key-Id": key["id"]}
    allowed = portal.get(path, headers={**selected, "Cookie": COOKIE + "=" + binding(access)})
    denied = portal.get(path, headers=selected)
    external = portal.get(path, headers={**token, "X-API-Key": key["secret"]})
    assert (allowed.status_code, denied.status_code, external.status_code) == (200, 401, 200)
    record_property(
        "observation", "画面キーIDと同一セッション200、Cookieなし401、外部の本人限定キーと本人認証200"
    )
