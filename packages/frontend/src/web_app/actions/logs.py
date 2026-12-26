"""アクセスログの取得・ページ移動・出力を扱う。"""

from __future__ import annotations

from typing import Any, NamedTuple
from urllib.parse import parse_qs, quote, unquote, urlencode

from apis import activity as activity_api
from apis.client import ResponseError
from js import window
from runtime.portal_download import DownloadNotice, audit_reader, save_blob
from runtime.portal_ui import ctx, route, viewer

from actions.activity import LoadedDimensions, load_dimensions, read_log_dimensions, time_params

PAGE_SIZE = 20


class AuditSelection(NamedTuple):
    """現在の閲覧者が監査一覧から選んだ詳細と、取得済みのページを結ぶ。"""

    page: str
    subject: str
    rows: list[dict[str, Any]]


class AuditReturn(NamedTuple):
    """同じ監査者が照合した実行IDとアクセス検索範囲。"""

    reader: tuple[object, ...]
    trace: str
    period: dict[str, Any]
    filters: dict[str, Any]


def remember_audit_return(trace: str) -> None:
    """現在のアクセス一覧で確認済みの実行だけを戻り先にする。"""
    ctx.pop("audit_return", None)
    subject = full_audit_viewer()
    period = ctx.get("log_period", {})
    if (
        route().startswith("audit-logs")
        and subject
        and ctx.get("audit_list_viewer") == subject
        and period.get("scope") == "audit"
        and any(row["request_id"] == trace for row in ctx.get("log_rows", ())[:PAGE_SIZE])
    ):
        ctx["audit_return"] = AuditReturn(
            audit_reader(ctx["me"]), trace, period.copy(), ctx["filters"].copy()
        )


def audit_return_selection() -> AuditReturn | None:
    """照合中の同じIDと同じ権限でのみ戻り先を返す。"""
    entry = ctx.get("audit_return")
    if (
        isinstance(entry, AuditReturn)
        and route() == "audit"
        and full_audit_viewer()
        and entry.reader == audit_reader(ctx["me"])
        and entry.trace == ctx.get("audit_id")
        and not ctx.get("audit_action")
        and any(row["request_id"] == entry.trace for row in ctx.get("rows", ()))
    ):
        return entry
    return None


async def fetch_audit_return(entry: AuditReturn, page: str) -> None:
    """同じ権限の再取得から、保存済みの実行IDだけを表示する。"""
    ctx.pop("log_rows", None)
    ctx.pop("audit_list_viewer", None)
    ctx.pop("access_download_notice", None)
    if not full_audit_viewer() or entry.reader != audit_reader(ctx["me"]):
        return
    if ctx["filters"]["unit"] != entry.filters["unit"]:
        return
    generation = object()
    navigation = ctx.get("navigation_read_generation")
    ctx.update(access_id=entry.trace, log_offset=0, audit_return_generation=generation)
    filters = ctx["filters"].copy()
    period = ctx.get("log_period")
    period_snapshot = period.copy() if isinstance(period, dict) else period

    def current() -> bool:
        return (
            route() == page
            and ctx.get("navigation_read_generation") is navigation
            and ctx.get("audit_return_generation") is generation
            and entry.reader == audit_reader(ctx.get("me") or {})
            and ctx.get("access_id") == entry.trace
            and ctx.get("log_offset") == 0
            and ctx.get("filters") == filters
            and ctx.get("log_period") == period_snapshot
        )

    params = {
        **entry.period,
        "request_id": entry.trace,
        "offset": 0,
        "limit": PAGE_SIZE + 1,
        "numbered": "true",
    }
    try:
        rows = await activity_api.logs(params)
    except Exception:
        if current():
            raise
        return
    if current():
        exact = [row for row in rows if row["request_id"] == entry.trace]
        if len(exact) != len(rows):
            raise ValueError("照合したID以外のアクセスログを受信しました。")
        ctx.update(log_rows=exact, log_period=entry.period.copy(), audit_list_viewer=full_audit_viewer())


class PersonalLogLabels(NamedTuple):
    """本人の一覧で確認した商品・所属の表示名だけを保持する。"""

    subject: str
    products: tuple[tuple[str, str, str], ...]
    projects: tuple[tuple[str, str], ...]


def personal_log_labels(subject: str, dimensions: LoadedDimensions) -> PersonalLogLabels:
    """監査や他の利用者の値を持ち込まず、今の本人一覧の表示名だけを選ぶ。"""
    products = tuple(
        (row["asset_id"], row["project"], row["name"])
        for row in dimensions.options
        if all(
            isinstance(row.get(key), str) and row[key].strip() for key in ("asset_id", "project", "name")
        )
    )
    own_units = dimensions.workspace.get("my_units", ())
    projects = tuple(
        (row["id"], row["name"])
        for row in dimensions.workspace.get("units", ())
        if row.get("kind") == "project"
        and isinstance(row.get("id"), str)
        and row["id"] in own_units
        and isinstance(row.get("name"), str)
        and row["name"].strip()
    )
    return PersonalLogLabels(subject, products, projects)


def inquiry_labels(row: dict[str, Any]) -> tuple[str, str]:
    """同じ本人が選んだ1件にだけ、既に許可された表示名を付ける。"""
    unknown = "未確認"
    labels: object = ctx.get("personal_log_labels")
    if (
        not isinstance(labels, PersonalLogLabels)
        or labels.subject != viewer()
        or row.get("actor") != labels.subject
    ):
        return unknown, unknown
    project = row.get("project")
    products = {
        name for asset, key, name in labels.products if asset == row.get("asset_id") and key == project
    }
    own = (ctx.get("me") or {}).get("projects", ())
    projects = {name for key, name in labels.projects if key == project and key in own}
    return (
        next(iter(products)) if len(products) == 1 else unknown,
        next(iter(projects)) if len(projects) == 1 else unknown,
    )


class AuditLogLabels(NamedTuple):
    """同じ閲覧権限と監査範囲で受け取った商品・利用者・組織の名前。"""

    reader: tuple[object, ...]
    unit: str
    products: dict[tuple[str, str], str]
    people: dict[str, str]
    units: dict[str, str]


def audit_log_labels(
    reader: tuple[object, ...], unit: str, dimensions: LoadedDimensions
) -> AuditLogLabels:
    """監査条件の候補と、閲覧できる名簿の表示名だけを使う。"""
    products = {
        (r["asset_id"], r["project"]): r["name"]
        for r in dimensions.options
        if r.get("asset_id") and r.get("name") and r.get("project")
    }
    people = {
        u["subject"]: u.get("full_name") or u.get("display_name") or u.get("username")
        for u in dimensions.workspace.get("users", ())
    }
    units = {u["id"]: u["name"] for u in dimensions.workspace.get("units", ()) if u.get("name")}
    return AuditLogLabels(reader, unit, products, people, units)


def audit_names(row: dict[str, Any], unit: str) -> tuple[str, str, str]:
    """権限変更後や別の担当範囲の名称は再利用しない。"""
    labels: object = ctx.get("audit_log_labels")
    me = ctx.get("me") or {}
    if (
        not isinstance(labels, AuditLogLabels)
        or not can_audit(me)
        or not viewer()
        or labels.reader != audit_reader(me)
        or labels.unit != unit
    ):
        return "", "", ""
    return (
        labels.products.get((row["asset_id"], row["project"]), ""),
        labels.units.get(row["project"], ""),
        labels.people.get(row["actor"]) or "",
    )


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
    pending = ctx.pop("pending_audit_return", None) if scope == "audit" else None
    navigation = ctx.get("navigation_read_generation")
    if scope == "audit" and not can_audit(ctx["me"]):
        return
    ctx.pop("personal_log_labels", None)
    ctx.pop("audit_log_labels", None)
    reader = audit_reader(ctx.get("me") or {})
    selected = object()
    ctx["personal_log_label_read"] = selected
    subject = viewer()
    try:
        if isinstance(pending, AuditReturn):
            original = (
                ctx.get("access_id"),
                ctx.get("log_offset"),
                ctx["filters"].copy(),
                (ctx.get("log_period") or {}).copy(),
            )

            def current() -> bool:
                return (
                    route() == page
                    and ctx.get("navigation_read_generation") is navigation
                    and ctx.get("personal_log_label_read") is selected
                    and pending.reader == audit_reader(ctx.get("me") or {})
                    and original
                    == (
                        ctx.get("access_id"),
                        ctx.get("log_offset"),
                        ctx.get("filters"),
                        ctx.get("log_period") or {},
                    )
                )

            if not current():
                return
            if (
                fresh := await read_log_dimensions("audit", pending.filters["unit"], current)
            ) is not None:
                ctx.update(workspace=fresh.workspace, dims=fresh.options, filters=pending.filters.copy())
                ctx["audit_log_labels"] = audit_log_labels(reader, pending.filters["unit"], fresh)
                await fetch_audit_return(pending, page)
            return
        dimensions = await load_dimensions(scope)
        offset = ctx.get("log_offset", 0)
        period = ctx.get("log_period") if offset else None
        await fetch_log_rows(period or {**time_params(), "scope": scope}, offset)
        if (
            subject
            and subject == viewer()
            and isinstance(dimensions, LoadedDimensions)
            and route() == page
            and ctx.get("personal_log_label_read") is selected
        ):
            if scope == "personal":
                ctx["personal_log_labels"] = personal_log_labels(subject, dimensions)
            elif reader == audit_reader(ctx["me"]):
                ctx["audit_log_labels"] = audit_log_labels(reader, ctx["filters"]["unit"], dimensions)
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
    ctx.pop("audit_return_generation", None)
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
    subject = viewer()
    row = await activity_api.log_detail(request_id, unit, scope)
    if route() == page and ctx.get("log_detail_load") is load_token and viewer() == subject:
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


async def load_named_detail(page: str) -> None:
    """一覧を経由しない詳細では、閲覧できた記録と同じ範囲で名称を補う。"""
    me = ctx.get("me") or {}
    subject = viewer()
    await load_detail(page)
    detail = ctx.get("log_detail")

    def current() -> bool:
        return (
            ctx.get("me") is me
            and ctx.get("log_detail") is detail
            and route() == page
            and subject == viewer()
        )

    if not subject or not detail or detail[0] != page or detail[3] or not current():
        return
    _, row, unit, _view = detail
    audit = page.startswith("audit-logs/")
    reader = audit_reader(me)
    if audit:
        if not can_audit(me) or audit_names(row, unit)[0]:
            return
    elif row.get("actor") != subject or inquiry_labels(row)[0] != "未確認":
        return
    try:
        names = await read_log_dimensions("audit" if audit else "personal", unit, current)
    except ResponseError as exc:
        if exc.status == 401:
            raise
        return
    if names is None or not current() or reader != audit_reader(me):
        return
    if audit:
        ctx["audit_log_labels"] = audit_log_labels(reader, unit, names)
    else:
        ctx["personal_log_labels"] = personal_log_labels(subject, names)
