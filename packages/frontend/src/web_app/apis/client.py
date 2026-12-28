"""認証済みのAPI通信とエラー記録を共通化する。"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, quote, urlencode

from js import window
from pyodide.http import pyfetch
from tsugite_logging.record import SCREENS, log_record, write_browser_event

store = window.portalSession
prefix = "/api"
guide_revision = ""


def invocation_path(asset: dict[str, Any], environment: str, project: str) -> str:
    """商品と環境から呼び出しパスを作る。"""
    segments = (asset.get("slug") or asset["id"], environment, project)
    return prefix + "/invoke/" + "/".join(quote(part, safe="") for part in segments)


class NumberedRows(list[dict[str, Any]]):
    """一覧の応答と同じ閲覧条件の総件数を保持する。"""

    def __init__(self, rows: list[dict[str, Any]], total: int) -> None:
        super().__init__(rows)
        self.total = total


class InputError(ValueError):
    """ポータルの入力または認証の条件を満たさない。"""


class FieldError(InputError):
    """修正が必要な入力欄と理由を保持する。"""

    def __init__(self, fields: dict[str, str]) -> None:
        self.fields = fields
        super().__init__(" ".join(fields.values()))


class ResponseStatusError(Exception):
    """アプリに到達する前にHTTPエラー応答を受け取った。"""


class ResponseError(ValueError):
    """APIの応答に対応するイベントはサーバー側で記録する。"""

    def __init__(self, *args: object, status: int | None = None) -> None:
        super().__init__(*args)
        self.status = status


# 起動時にセッションから利用者を取得する関数を設定する。
def _anonymous() -> str | None:
    return None


viewer: Callable[[], str | None] = _anonymous


def screen() -> str | None:
    """ログに残せる画面識別子を返す。"""
    if not viewer():
        return "login"
    page = str(window.location.hash).lstrip("#/").partition("?")[0].partition("/")[0] or "home"
    return page if page in SCREENS else None


def report(
    exc: Exception,
    operation: str,
    *,
    route: str | None = None,
    status: int | None = None,
    method: str | None = None,
    request_id: str | None = None,
) -> None:
    """画面と操作を添えてエラーを記録する。"""
    if isinstance(exc, ResponseError):
        return
    user_error = (
        (status is not None and 400 <= status < 500)
        or isinstance(exc, InputError)
        or getattr(exc, "user_error", False)
    )
    entry = log_record(
        "ui.error",
        source="browser",
        screen=screen(),
        actor_id=viewer(),
        user_error=user_error,
        failed=not user_error,
        reason=type(exc).__name__,
        operation=operation,
        route=route,
        status=status,
        method=method,
        request_id=request_id,
        asset_id=str(window.location.hash).lstrip("#/").partition("/")[2]
        if screen() in {"api", "apply", "edit"}
        else None,
    )
    write_browser_event(window, entry)


def screen_headers() -> dict[str, str]:
    """呼び出し元画面を示すヘッダーを作る。"""
    page = screen()
    return {"X-Tsugite-Screen": page} if page else {}


async def api(
    path: str,
    method: str = "GET",
    data: object | None = None,
    *,
    success_status: int | None = None,
    receive_request_id: Callable[[str], None] | None = None,
) -> Any:
    """認証情報を付けてポータルAPIを呼び出す。"""
    headers = screen_headers()
    token = store.getItem("access")
    if token:
        headers["Authorization"] = "Bearer " + str(token)
    opts = {"method": method, "headers": headers}
    if data is not None:
        headers["Content-Type"] = "application/json"
        opts["body"] = json.dumps(data)
    # 可変の識別子を除いたパスを記録する。
    endpoint = "/api/" + path.split("?", 1)[0].strip("/").split("/", 1)[0]
    try:
        result = await pyfetch(prefix + path, **opts)
    except Exception as exc:
        report(exc, "fetch", route=endpoint, method=method)
        raise ResponseError("APIから応答を取得できませんでした") from exc
    try:
        value = await result.json()
    except (ValueError, TypeError) as exc:
        if result.ok:
            report(
                exc,
                "decode_response",
                route=endpoint,
                method=method,
                request_id=result.headers.get("x-request-id"),
            )
            raise ResponseError("APIの応答を読み取れませんでした") from exc
        value = {}
    if not result.ok:
        if result.status == 401 and token and store.getItem("access") == token:
            store.removeItem("access")
        if not result.headers.get("x-request-id"):
            # アプリに到達する前の拒否を記録する。
            report(ResponseStatusError(), "fetch", route=endpoint, method=method, status=result.status)
        detail = value.get("detail") if isinstance(value, dict) else None
        if isinstance(detail, list):
            fields = {}
            for issue in detail:
                if not isinstance(issue, dict):
                    continue
                loc = [str(k) for k in issue.get("loc", []) if k not in ("body", "query", "path")]
                key = ".".join(loc)
                kind = issue.get("type", "")
                limits = issue.get("ctx", {})
                if (
                    result.status == 422
                    and method == "POST"
                    and path == "/members"
                    and key == "email"
                    and kind == "string_pattern_mismatch"
                ):
                    fields[key] = "メールアドレスを name@example.test のような形式で入力してください。"
                    continue
                if kind == "string_pattern_mismatch" and key == "slug":
                    message = (
                        "先頭を半角英小文字にし、英小文字・数字・単語間のハイフンで入力してください。"
                    )
                elif kind == "string_too_short":
                    message = f"{limits.get('min_length', 1)}文字以上で入力してください。"
                elif kind == "string_too_long":
                    message = f"{limits.get('max_length')}文字以内で入力してください。"
                elif kind == "missing":
                    message = "入力してください。"
                else:
                    message = issue.get("msg") or "入力内容を確認してください。"
                fields[key] = f"{key}：{message}" if key else str(message)
            if fields:
                raise FieldError(fields)
        fallback = {
            401: "セッションの有効期限が切れました。再度ログインしてください。",
            403: "この操作を行う権限がありません。",
        }
        raise ResponseError(
            str(
                detail
                if isinstance(detail, str)
                else fallback.get(
                    result.status, "処理できませんでした。時間をおいて再度お試しください。"
                )
            ),
            status=result.status,
        )
    if success_status is not None and result.status != success_status:
        raise ResponseError("操作の確定結果を確認できませんでした。", status=result.status)
    if receive_request_id is not None:
        receive_request_id(str(result.headers.get("x-request-id") or ""))
    if isinstance(value, list) and (total := result.headers.get("x-total-count")):
        return NumberedRows(value, int(total))
    return value


async def open_browser_session(refresh: str) -> str:
    """ログイン直後の更新資格で、画面用のCookieとアクセストークンを受け取る。"""
    result = await pyfetch(
        prefix + "/auth/session",
        method="POST",
        headers={"Authorization": "Refresh " + refresh},
        credentials="same-origin",
        redirect="error",
    )
    if not result.ok:
        raise InputError("ログインをやり直してください")
    token: str = (await result.json())["access_token"]
    return token


async def callback(cfg: dict[str, Any]) -> None:
    """認可コードをアクセストークンと交換する。"""
    params = parse_qs(str(window.location.search).lstrip("?"))
    if "code" not in params and "error" not in params:
        return
    window.history.replaceState(None, "", str(window.location.pathname))
    state = store.getItem("oauth_state")
    verifier = store.getItem("pkce")
    store.removeItem("oauth_state")
    store.removeItem("pkce")
    if not state or not verifier or params.get("state") != [str(state)] or "code" not in params:
        raise InputError("ログインをやり直してください")
    payload = urlencode(
        {
            "grant_type": "authorization_code",
            "client_id": cfg["client_id"],
            "code": params["code"][0],
            "redirect_uri": str(window.location.origin) + "/",
            "code_verifier": str(verifier),
        }
    )
    result = await pyfetch(
        cfg["domain"] + "/oauth2/token",
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=payload,
    )
    if not result.ok:
        raise ValueError("ログインをやり直してください")
    refresh = (await result.json()).get("refresh_token")
    if not refresh:
        raise InputError("ログインをやり直してください")
    store.setItem("access", await open_browser_session(refresh))


async def request_object(path: str, *args: Any) -> dict[str, Any]:
    """オブジェクトを返すAPIの応答を読み取る。"""
    result: dict[str, Any] = await api(path, *args)
    return result


async def request_rows(path: str) -> list[dict[str, Any]]:
    """レコードの配列を返すAPIの応答を読み取る。"""
    result: list[dict[str, Any]] = await api(path)
    return result
