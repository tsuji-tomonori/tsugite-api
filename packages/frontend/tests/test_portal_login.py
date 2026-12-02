"""ログイン手順と認証チャレンジを検証する。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock, call

import pytest


def login(module: ModuleType) -> Any:
    return module.PortalLogin({"client_id": "web", "identity_endpoint": "https://identity.example"})


def test_invitation_and_totp_setup(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """初回パスワードの変更から認証アプリ登録まで、各応答のセッションを次の処理に渡す。"""
    module = portal_module("apis.portal_auth")
    monkeypatch.setattr(module.client, "open_browser_session", AsyncMock(return_value="access"))
    flow = login(module)
    flow.call = AsyncMock(
        side_effect=[
            {
                "ChallengeName": "NEW_PASSWORD_REQUIRED",
                "Session": "invite",
                "ChallengeParameters": {"USER_ID_FOR_SRP": "canonical"},
            },
            {"ChallengeName": "MFA_SETUP", "Session": "setup"},
            {"SecretCode": "MANUALKEY", "Session": "associated"},
            {"Status": "SUCCESS", "Session": "verified"},
            {"AuthenticationResult": {"RefreshToken": "fixture-refresh"}},
        ]
    )
    assert asyncio.run(flow.submit(username=" invited ", password=" temporary ")) is None
    assert flow.step == "new_password"
    assert asyncio.run(flow.submit(password=" replacement ")) is None
    assert (flow.step, flow.secret) == ("setup", "MANUALKEY")
    assert asyncio.run(flow.submit(code="001234")) == "access"
    assert flow.call.await_args_list == [
        call(
            "InitiateAuth",
            ClientId="web",
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": "invited", "PASSWORD": " temporary "},
        ),
        call(
            "RespondToAuthChallenge",
            ClientId="web",
            Session="invite",
            ChallengeName="NEW_PASSWORD_REQUIRED",
            ChallengeResponses={"USERNAME": "canonical", "NEW_PASSWORD": " replacement "},
        ),
        call("AssociateSoftwareToken", Session="setup"),
        call("VerifySoftwareToken", Session="associated", UserCode="001234"),
        call(
            "RespondToAuthChallenge",
            ClientId="web",
            Session="verified",
            ChallengeName="MFA_SETUP",
            ChallengeResponses={"USERNAME": "canonical"},
        ),
    ]
    assert (flow.step, flow.secret, flow.session) == ("signin", None, None)


def test_returning_user_retries_mfa(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """登録済みの利用者は確認コードを間違えても同じ画面で再入力できる。"""
    module = portal_module("apis.portal_auth")
    monkeypatch.setattr(module.client, "open_browser_session", AsyncMock(return_value="ok"))
    flow = login(module)
    flow.call = AsyncMock(
        side_effect=[
            {"ChallengeName": "SOFTWARE_TOKEN_MFA", "Session": "pending"},
            module.LoginError("CodeMismatchException"),
            {"AuthenticationResult": {"RefreshToken": "fixture-refresh"}},
        ]
    )
    assert asyncio.run(flow.submit(username="member", password="password")) is None
    with pytest.raises(ValueError, match="確認コードが一致しません"):
        asyncio.run(flow.submit(code="000000"))
    assert flow.step == "mfa"
    assert asyncio.run(flow.submit(code="000001")) == "ok"
    assert flow.call.await_args.kwargs["ChallengeResponses"] == {
        "USERNAME": "member",
        "SOFTWARE_TOKEN_MFA_CODE": "000001",
    }


def test_reset_returns_to_signin(portal_module: Callable[[str], ModuleType]) -> None:
    """再設定コードを受け取った利用者は新しいパスワードを設定してログイン画面に戻れる。"""
    flow = login(portal_module("apis.portal_auth"))
    flow.reset("forgot")
    flow.call = AsyncMock(return_value={})
    asyncio.run(flow.submit(username="member"))
    assert flow.step == "confirm_reset"
    assert asyncio.run(flow.submit(password="new-password", code="001234")) is None
    assert flow.step == "signin"
    assert flow.call.await_args_list == [
        call("ForgotPassword", ClientId="web", Username="member"),
        call(
            "ConfirmForgotPassword",
            ClientId="web",
            Username="member",
            ConfirmationCode="001234",
            Password="new-password",
        ),
    ]


def test_credentials_sent_to_identity_service(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """パスワードは認証サービスへのPOST本文だけで送信し、エラーは日本語で表示する。"""
    module = portal_module("apis.portal_auth")
    fetch = AsyncMock(
        return_value=SimpleNamespace(
            ok=False,
            json=AsyncMock(
                return_value={"__type": "service#NotAuthorizedException", "message": "upstream detail"}
            ),
        )
    )
    monkeypatch.setattr(module, "pyfetch", fetch)
    flow = login(module)
    with pytest.raises(ValueError, match="入力内容を確認"):
        asyncio.run(flow.submit(username="member", password=" test "))
    assert fetch.await_args is not None
    args, kwargs = fetch.await_args
    assert args == ("https://identity.example",)
    assert kwargs["method"] == "POST" and kwargs["redirect"] == "error"
    assert kwargs["headers"]["X-Amz-Target"] == "AWSCognitoIdentityProviderService.InitiateAuth"
    assert json.loads(kwargs["body"])["AuthParameters"]["PASSWORD"] == " test "


@pytest.mark.parametrize(
    ("state", "verifier", "refresh", "bound", "success"),
    [
        pytest.param(
            "current",
            "proof",
            "fixture",
            True,
            True,
            id="signed-in",
            marks=pytest.mark.case_detail(
                "認可コードを交換しCookieと対になる画面トークンだけを保存する。"
            ),
        ),
        pytest.param(
            "old",
            "proof",
            "fixture",
            True,
            False,
            id="state",
            marks=pytest.mark.case_detail("別のログイン試行のstateを拒否する。"),
        ),
        pytest.param(
            "current",
            "",
            "fixture",
            True,
            False,
            id="verifier",
            marks=pytest.mark.case_detail("PKCEの検証値を失った場合は交換しない。"),
        ),
        pytest.param(
            "current",
            "proof",
            "",
            True,
            False,
            id="missing-refresh",
            marks=pytest.mark.case_detail("更新資格のない応答から画面セッションを作らない。"),
        ),
        pytest.param(
            "current",
            "proof",
            "fixture",
            False,
            False,
            id="denied",
            marks=pytest.mark.case_detail("画面セッションの発行が拒否されたらログインを成立させない。"),
        ),
    ],
)
def test_pkce_browser_session(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    state: str,
    verifier: str,
    refresh: str,
    bound: bool,
    success: bool,
) -> None:
    """PKCEのstateと検証値を一度だけ使い、画面セッションの発行に成功した場合だけログインを保存する。"""
    client = portal_module("apis.client")
    store = Mock()
    store.getItem.side_effect = {"oauth_state": state, "pkce": verifier}.get
    window = Mock()
    window.location.search = "?code=fixture-code&state=current"
    window.location.pathname = "/"
    window.location.origin = "https://portal.example"
    fetch = AsyncMock(
        side_effect=[
            SimpleNamespace(
                ok=True,
                json=AsyncMock(return_value={"refresh_token": refresh, "access_token": "upstream"}),
            ),
            SimpleNamespace(ok=bound, json=AsyncMock(return_value={"access_token": "bound-access"})),
        ]
    )
    monkeypatch.setattr(client, "window", window)
    monkeypatch.setattr(client, "pyfetch", fetch)
    monkeypatch.setattr(client, "store", store)
    callback = client.callback({"client_id": "portal", "domain": "https://id.example"})
    if success:
        asyncio.run(callback)
        store.setItem.assert_called_once_with("access", "bound-access")
    else:
        with pytest.raises(client.InputError):
            asyncio.run(callback)
        store.setItem.assert_not_called()
    assert store.removeItem.call_args_list == [call("oauth_state"), call("pkce")]
    if state != "current" or not verifier:
        fetch.assert_not_awaited()
    elif refresh:
        assert fetch.await_args == call(
            "/api/auth/session",
            method="POST",
            headers={"Authorization": "Refresh fixture"},
            credentials="same-origin",
            redirect="error",
        )
