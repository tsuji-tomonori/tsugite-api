"""アクセスログの取得・ページ移動・出力を扱う。"""

from __future__ import annotations

from typing import Any, NamedTuple
from urllib.parse import parse_qs, quote, unquote, urlencode

from apis import activity as activity_api
from apis.client import ResponseError
from js import window
from runtime.portal_download import DownloadNotice, audit_reader, save_blob
from runtime.portal_ui import ctx, route, viewer

from actions.activity import load_dimensions, time_params

PAGE_SIZE = 20


class AuditSelection(NamedTuple):
    """現在の閲覧者が監査一覧から選んだ詳細と、取得済みのページを結ぶ。"""

    page: str
    subject: str
    rows: list[dict[str, Any]]


def can_audit(me: dict[str, Any]) -> bool:
    """利用者に監査範囲があるか判定する。"""
    return bool(me.get("admin") or me.get("auditor") or me.get("leads"))


def log_export_selection() -> tuple[object, ...]:
    """監査履歴に適用した期間と条件を取得する。"""
    return (
        audit_reader(ctx.get("me") or {}),
        ctx.get("log_period", {}).copy(),
        ctx.get("access_id", ""),
    )


async def download_logs() -> None:
    """検索結果を最後のカーソルまでダウンロードする。"""
    ctx.pop("access_download_notice", None)
    selection = log_export_selection()
    params = {**ctx["log_period"], "request_id": ctx.get("access_id", "")}
    audit = params.get("scope") == "audit"
    count = 0
    parts = window.Array.new()
    while True:
        res = await activity_api.download_chunk(params)
        if not res.ok:
            raise ValueError("ログを取得できませんでした")
        chunk = await res.js_response.blob()
        if audit:
            # サーバーのJSON Linesは、行の内部に改行を入れず、各行を改行で終える。
            count += str(await chunk.text()).count("\n")
        parts.push(chunk)
        cursor = res.js_response.headers.get("x-next-cursor")
        if not cursor:
            break
        params["cursor"] = str(cursor)
    filename = "access-log.jsonl"
    save_blob(window.Blob.new(parts), filename)
    if audit:
        ctx["access_download_notice"] = DownloadNotice(selection, filename, count)


async def log_page(offset: int) -> None:
    """検索期間を保って指定位置に移動する。"""
    await fetch_log_rows(ctx["log_period"], offset)


def full_audit_viewer() -> str | None:
    """全体を閲覧できる場合だけ、表示中の監査一覧の利用者を返す。"""
    me = ctx.get("me") or {}
    return viewer() if me.get("admin") or me.get("auditor") else None


def audit_selection(path: str) -> None:
    """今の監査一覧から選んだ詳細だけを、左側の一覧と一緒に表示する。"""
    ctx.pop("audit_pair_target", None)
    rows: object = ctx.get("log_rows")
    if (
        isinstance(rows, list)
        and (subject := full_audit_viewer())
        and subject == ctx.get("audit_list_viewer")
    ):
        ctx["audit_pair_target"] = AuditSelection(path, subject, rows)


def audit_pair_rows(page: str) -> list[dict[str, Any]]:
    """現在の監査担当と同じ検索結果のページに含まれる行だけを描画に渡す。"""
    current: object = ctx.get("audit_pair")
    rows: object = ctx.get("log_rows")
    if (
        isinstance(current, AuditSelection)
        and current.page == page
        and current.subject == full_audit_viewer()
        and current.rows is rows
    ):
        return current.rows[:PAGE_SIZE]
    return []


def detail_path(request_id: str, unit: str = "", view: str = "", *, audit: bool = False) -> str:
    """監査範囲とリクエストIDを含む詳細URLを作る。"""
    params = {k: v for k, v in (("unit", unit), ("view", view)) if v}
    root = "audit-logs/" if audit else "logs/"
    return root + quote(request_id, safe="") + ("?" + urlencode(params) if params else "")


async def load_logs(page: str) -> None:
    """閲覧範囲を確認して一覧を読み込む。"""
    scope = "audit" if page == "audit-logs" else "personal"
    if ctx.get("log_scope") != scope:
        ctx.update(log_offset=0, access_id="", log_scope=scope)
    if scope == "audit" and not can_audit(ctx["me"]):
        return
    await load_dimensions(scope)
    offset = ctx.get("log_offset", 0)
    period = ctx.get("log_period") if offset else None
    subject = viewer()
    try:
        await fetch_log_rows(period or {**time_params(), "scope": scope}, offset)
    except ResponseError as exc:
        if scope == "audit" and exc.status == 503 and route() == page and subject == viewer():
            ctx["audit_list_retry_pending"] = True
        raise


async def fetch_log_rows(period: dict[str, Any], offset: int) -> None:
    """指定期間と位置のログを取得する。"""
    params = {
        **period,
        "request_id": ctx.get("access_id", ""),
        "offset": offset,
        "limit": PAGE_SIZE + 1,
        "numbered": "true",
    }
    subject = full_audit_viewer()
    ctx.pop("audit_list_viewer", None)
    rows = await activity_api.logs(params)
    if period["scope"] == ctx.get("log_scope"):
        ctx.update(log_rows=rows, log_offset=offset, log_period=period)
        if period["scope"] == "audit" and subject and subject == full_audit_viewer():
            ctx["audit_list_viewer"] = subject


async def load_detail(page: str) -> None:
    """遷移先のリクエスト一件を読み込む。"""
    ctx.pop("log_detail", None)
    ctx.pop("audit_pair", None)
    selected: object = ctx.pop("audit_pair_target", None)
    load_token = object()
    ctx["log_detail_load"] = load_token
    root, _, key_query = page.partition("/")
    key, _, query = key_query.partition("?")
    params = parse_qs(query)
    request_id = unquote(key)
    unit = params.get("unit", [""])[0]
    scope = "audit" if root == "audit-logs" else "personal"
    row = await activity_api.log_detail(request_id, unit, scope)
    if route() == page and ctx.get("log_detail_load") is load_token:
        rows: object = ctx.get("log_rows")
        view = params.get("view", [""])[0]
        ctx["log_detail"] = (page, row, unit, view)
        if (
            scope == "audit"
            and isinstance(selected, AuditSelection)
            and selected.page == page
            and not view
            and selected.subject == full_audit_viewer() == ctx.get("audit_list_viewer")
            and selected.rows is rows
            and unit == (ctx.get("log_period") or {}).get("unit", "")
            and row["request_id"] == request_id
            and any(item["request_id"] == request_id for item in selected.rows[:PAGE_SIZE])
        ):
            ctx["audit_pair"] = selected
