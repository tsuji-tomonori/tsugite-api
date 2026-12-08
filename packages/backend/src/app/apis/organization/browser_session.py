"""Cognitoの更新資格から画面専用のセッションを発行・終了する。"""

import time

from app.core.auth import identify
from app.core.browser_session import COOKIE, binding
from app.core.config import local_demo, settings
from app.integrations.identity import identity_client
from app.outputs.common import Deleted
from app.outputs.portal import DemoToken
from app.schemas.errors import domain_errors
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException, Request, Response

router = APIRouter()


#: ログインしたブラウザーに画面用セッションを発行する
@router.post(
    "/auth/session",
    responses={200: {"model": DemoToken}, **domain_errors(401, 503)},
    openapi_extra={
        "x-design-auth": "ログイン直後の更新トークンをAuthorizationのRefresh方式で送信する。"
    },
)
def open_browser_session(request: Request, response: Response):
    if local_demo():
        raise HTTPException(401, "ログイン方式を確認してください")
    scheme, _, refresh = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "refresh" or not refresh or len(refresh) > 16384:
        raise HTTPException(401, "再度ログインしてください")
    try:
        #: 利用者・グループの管理（Cognitoユーザープール） / 更新資格を検証してアクセストークンを取得
        result = identity_client().initiate_auth(
            ClientId=settings()["portal_client"],
            AuthFlow="REFRESH_TOKEN_AUTH",
            AuthParameters={"REFRESH_TOKEN": refresh},
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] in {
            "NotAuthorizedException",
            "InvalidParameterException",
            "UserNotFoundException",
        }:
            raise HTTPException(401, "再度ログインしてください") from None
        raise HTTPException(503, "認証サービスに接続できませんでした") from None
    except BotoCoreError:
        raise HTTPException(503, "認証サービスに接続できませんでした") from None
    access = result.get("AuthenticationResult", {}).get("AccessToken")
    if not access:
        raise HTTPException(401, "再度ログインしてください")
    actor = identify(access)
    if actor.machine:
        raise HTTPException(401, "再度ログインしてください")
    response.set_cookie(
        COOKIE,
        binding(access),
        max_age=max(0, actor.expires - int(time.time())),
        secure=True,
        httponly=True,
        samesite="strict",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"access_token": access}


#: ブラウザーの画面用セッションを終了する
@router.delete("/auth/session", responses={200: {"model": Deleted}})
def close_browser_session(response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")
    return {"deleted": True}
