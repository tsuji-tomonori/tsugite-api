"""ポータルの本人照会と画面操作をログインしたブラウザーに結び付ける。"""

import hmac

from fastapi import HTTPException, Request

COOKIE = "__Host-tsugite-session"


def binding(access: str) -> str:
    from app.core.access_token import signer

    key = signer()
    return hmac.digest(
        key.encode() if isinstance(key, str) else key, b"portal-session\0" + access.encode(), "sha256"
    ).hex()


def require_binding(request: Request, access: str) -> None:
    from app.core.config import local_demo

    if local_demo():
        return
    value = request.cookies.get(COOKIE, "")
    if not value or not hmac.compare_digest(value.encode(), binding(access).encode()):
        raise HTTPException(401, "再度ログインしてください")
