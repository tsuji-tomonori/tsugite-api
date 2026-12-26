"""アクセスログと監査履歴の一覧・詳細を表示する。"""

from __future__ import annotations

from typing import Any

from actions.logs import (
    PAGE_SIZE,
    audit_names,
    audit_pair_rows,
    audit_selection,
    can_audit,
    detail_path,
    download_logs,
    inquiry_labels,
    log_export_selection,
    log_page,
)
from content.access_log_display import detail_fields, local_time, result_label
from content.portal_labels import DEVICE_TIME, LABEL
from puepy import t
from routing.audit_navigation import trace_lookup
from routing.portal_navigation import go, load
from runtime.portal_download import download_notice
from runtime.portal_ui import action, ctx, render, route

from components import chat_views
from components.activity_filters import filters_view
from components.controls import btn
from components.list_layout import download_button
from components.pagination import page_limit, pagination
from components.work_tabs import audit_tabs


def select_audit_link(path: str, event: Any) -> None:
    """別タブで開く操作には、現在の一覧の選択を引き継がない。"""
    if not (event.ctrlKey or event.metaKey or event.shiftKey or event.altKey):
        audit_selection(path)


def request_link(request_id: str, path: str) -> None:
    """リクエストIDから呼び出しの詳細を開く。"""
    attrs = (
        {"on_click": lambda event: select_audit_link(path, event)}
        if path.startswith("audit-logs/")
        else {}
    )
    t.a(request_id, href="#/" + path, classes="mono", data_list_row="true", **attrs)


def follow_row(path: str, event: Any) -> None:
    """行内の明示的なリンクやボタンに詳細遷移が重ならないようにする。"""
    if not event.target.closest("a, button"):
        if path.startswith("audit-logs/"):
            select_audit_link(path, event)
        action(go, path)(event)


def logs_view(scope: str = "personal") -> None:
    """閲覧範囲に応じたアクセスログ一覧を描画する。"""
    if scope == "audit" and not can_audit(ctx["me"]):
        t.p("監査履歴を閲覧する権限がありません。")
        return
    if scope == "audit":
        audit_tabs("audit-logs")
    if "log_rows" not in ctx:
        retry = scope == "audit" and ctx.get("audit_list_retry_pending")
        attrs = {"data_list_retry_pending": "true"} if retry else {}
        t.p("ログを取得できませんでした。", **attrs)
        btn("再読み込み", load, intent="view")
        return
    classes = "list-tools log-tools audit-log-tools" if scope == "audit" else "list-tools log-tools"
    with t.div(classes=classes):
        filters_view(False, scope=scope)
        if ctx["log_rows"]:
            download_button("アクセスログをダウンロード", action(download_logs))
    if scope == "audit" and (
        notice := download_notice(ctx.get("access_download_notice"), log_export_selection())
    ):
        t.p(notice, role="status")
    rows = ctx["log_rows"]
    if not rows:
        t.p("条件に一致するアクセスログはありません。", classes="empty")
        if offset := ctx.get("log_offset", 0):
            pagination(
                "アクセスログのページ",
                offset // PAGE_SIZE + 1,
                page_limit(offset, PAGE_SIZE, False, getattr(rows, "total", None)),
                lambda n: log_page((n - 1) * PAGE_SIZE),
            )
        return
    workspace = ctx.get("workspace", {})
    names = {u["id"]: u["name"] for u in workspace.get("units", [])}
    users = {u["subject"]: u["username"] for u in workspace.get("users", [])}
    assets = {item["asset_id"]: item["name"] for item in ctx.get("dims", [])}
    label = "監査履歴一覧" if scope == "audit" else "アクセスログ一覧"
    with t.div(
        classes="resource-table result-table log-table", tabindex="0", role="region", aria_label=label
    ):
        with t.table(aria_label=label):
            with t.thead():
                with t.tr():
                    for title in (
                        "対象API",
                        "HTTPステータス",
                        *(("呼び出し主体", "利用プロジェクト") if scope == "audit" else ()),
                        f"記録時刻（{DEVICE_TIME}）",
                        "操作",
                        "リクエストID",
                        "処理時間",
                        *(("照合",) if scope == "audit" else ()),
                    ):
                        t.th(title, scope="col")
            with t.tbody():
                for row in rows[:PAGE_SIZE]:
                    path = detail_path(row["request_id"], ctx["filters"]["unit"], audit=scope == "audit")
                    with t.tr(on_click=lambda event, target=path: follow_row(target, event)):
                        t.td(assets.get(row.get("asset_id", ""), row.get("asset_id")) or "未記録")
                        status = row["status"]
                        t.td(
                            f"{status} {result_label(status)}",
                            classes="http-failure" if status >= 400 else "http-success",
                        )
                        if scope == "audit":
                            t.td(users.get(row["actor"], row["actor"]))
                            t.td(names.get(row["project"], row["project"]) or "未記録")
                        t.td(local_time(row["at"]), title=row["at"])
                        t.td(row["method"] + " " + (row["operation"] or "未記録"))
                        with t.td():
                            request_link(row["request_id"], path)
                        t.td(f"{row['duration_ms']} ms")
                        if scope == "audit":
                            with t.td():
                                btn("業務操作履歴で照合", trace_lookup, row["request_id"], intent="view")
    offset = ctx.get("log_offset", 0)
    pagination(
        "アクセスログのページ",
        offset // PAGE_SIZE + 1,
        page_limit(offset, PAGE_SIZE, len(rows) > PAGE_SIZE, getattr(rows, "total", None)),
        lambda n: log_page((n - 1) * PAGE_SIZE),
        status=f"{offset + 1}～{offset + min(len(rows), PAGE_SIZE)}件",
    )


def detail_view() -> None:
    """選択した呼び出しの情報と関連操作を描画する。"""
    audit = route().startswith("audit-logs/")
    detail = ctx.get("log_detail")
    if not detail or detail[0] != route():
        return
    path, row, unit, view = detail
    key = row["request_id"]
    if audit and not view:
        audit_tabs("audit-logs")
    if not audit and view in ("", "inquiry"):
        personal_log_tabs(key, unit, view)
    if view in ("inquiry", "chat"):
        label = "監査履歴の詳細へ戻る" if audit else "アクセスログの詳細へ戻る"
        t.a(label, href="#/" + detail_path(key, unit, audit=audit))
        if view == "inquiry" and not audit:
            with t.div(classes="personal-log-inquiry"):
                inquiry_log_summary(row)
                chat_views.home(ctx, render, log=row, path=path, inquiry_only=True)
        else:
            chat_views.home(ctx, render, log=row, path=path, inquiry_only=view == "inquiry")
        return
    if audit and (entries := audit_pair_rows(path)):
        with t.div(classes="paired-layout"):
            with t.section(classes="paired-list", aria_label="選択できる監査履歴"):
                for entry in entries:
                    entry_id = entry["request_id"]
                    target = detail_path(entry_id, unit, audit=True)
                    attrs = {"aria_current": "page"} if entry_id == key else {}
                    t.a(
                        entry_id,
                        href="#/" + target,
                        on_click=lambda event, link=target: select_audit_link(link, event),
                        **attrs,
                    )
            with t.div():
                log_detail_body(row, unit, audit=audit)
    else:
        log_detail_body(row, unit, audit=audit)


def personal_log_tabs(key: str, unit: str, current: str) -> None:
    """同じ本人ログの詳細と問い合わせを、既存のURLで切り替える。"""
    with t.nav(classes="personal-log-tabs", aria_label="アクセスログ詳細の表示"):
        for label, view in (("リクエスト", ""), ("問い合わせ", "inquiry")):
            attrs = {"aria_current": "page"} if view == current else {}
            t.a(label, href="#/" + detail_path(key, unit, view), **attrs)


def inquiry_log_summary(row: dict[str, Any]) -> None:
    """本人が問い合わせる呼び出しを、すでに表示できる項目だけで示す。"""
    fields = dict(detail_fields(row))
    product, project = inquiry_labels(row)
    title = "問い合わせ対象の呼び出し"
    with t.section(classes="box log-detail", aria_label=title):
        t.h2(title)
        with t.table(aria_label=title):
            with t.tbody():
                for label, value in (
                    ("商品", product),
                    ("リクエストID", fields["リクエストID"]),
                    ("結果", fields["結果"]),
                    ("操作", f"{fields['HTTPメソッド']} {fields['操作パス']}"),
                    ("所属（利用プロジェクト）", project),
                    ("環境", LABEL.get(fields["環境"], "未確認")),
                    ("応答", fields["応答"]),
                    ("処理時間", fields["処理時間"]),
                ):
                    with t.tr():
                        t.th(label, scope="row")
                        t.td(value)


def log_detail_body(row: dict[str, Any], unit: str, *, audit: bool) -> None:
    """商品・リクエストと実行結果を並べ、同じ表に追跡用の識別子を残す。"""
    key = row["request_id"]
    fields = dict(detail_fields(row, show_limit=not audit))
    if audit:
        product, project, actor = audit_names(row, unit)
    else:
        product, project = inquiry_labels(row)
    environment = LABEL.get(fields["環境"], fields["環境"])

    def heading(title: str, icon: str) -> None:
        with t.tr(role="row"), t.td(colspan="2", role="cell"):
            t.h2(title, classes="panel-heading", data_icon=icon)

    def fact(label: str, data: str, style: str = "") -> None:
        with t.tr(role="row", classes="log-request-id" if label == "リクエストID" else ""):
            t.th(label, scope="row", role="rowheader")
            t.td(data, classes=style, role="cell")

    with t.div(classes="box log-detail"):
        with t.table(classes="log-record", aria_label="呼び出しの詳細", role="table"):
            with t.tbody(classes="work-panel log-request", role="rowgroup"):
                heading(
                    "アクセスログ" if audit else product if product != "未確認" else "リクエスト",
                    "shield" if audit else "box",
                )
                if audit:
                    fact("実行者", actor or fields["呼び出し元ID"])
                    fact("商品", product or fields["API ID"])
                    if version := row.get("spec_api_version"):
                        fact("実行時の仕様版", version)
                with t.tr(role="row"):
                    t.th("結果", scope="row", role="rowheader")
                    with t.td(role="cell"):
                        t.span(
                            fields["結果"],
                            classes="status-chip "
                            + ("rejected" if row["status"] >= 400 else "approved"),
                        )
                if not audit:
                    for label in ("HTTPメソッド", "操作パス", "リクエストID"):
                        fact(label, fields[label], "mono")
                fact(
                    "プロジェクト",
                    project if project and project != "未確認" else fields["利用プロジェクトID"],
                )
                fact("環境", environment)
            with t.tbody(classes="work-panel log-response", role="rowgroup"):
                heading("リクエスト詳細" if audit else "呼び出し結果", "history")
                if audit:
                    for label in ("リクエストID", "HTTPメソッド", "操作パス"):
                        fact(label, fields[label], "mono")
                for label in ("呼び出し開始", "応答", "処理時間", "エラーコード", "制限の種類"):
                    if label in fields:
                        fact(label, fields[label], "mono" if label == "エラーコード" else "")
                if row["status"] >= 400:
                    guidance = {
                        401: "認証情報の有効期限を確認してください。",
                        403: "対象のプロジェクトと環境での利用権を確認してください。",
                        429: "利用上限を確認し、時間をおいて再度お試しください。",
                        502: "接続先から正常な応答が得られませんでした。",
                    }
                    with t.tr(role="row"), t.td(colspan="2", role="cell"):
                        t.p(
                            guidance.get(
                                row["status"], "エラーコードとリクエストIDを添えて問い合わせできます。"
                            ),
                            classes="log-warning",
                        )
                with t.tr(role="row"), t.td(colspan="2", role="cell"):
                    with t.div(classes="btn-grouping log-links"):
                        for label, target in (
                            ("このIDで問い合わせる", "inquiry"),
                            ("このIDでチャットに質問", "chat"),
                        ):
                            btn(label, go, detail_path(key, unit, target, audit=audit), intent="view")
                        if ctx["me"]["admin"]:
                            t.a("対象APIを開く", href="#/api/" + row["asset_id"])
                        if can_audit(ctx["me"]):
                            btn("業務操作履歴で照合", trace_lookup, key, intent="view")
            with t.tbody(classes="work-panel log-identifiers", role="rowgroup"):
                heading("記録された識別子と実行情報", "clipboard")
                for label in ("API ID", "呼び出し元ID", "キーID", "提供元ID", "利用プロジェクトID"):
                    fact(label, fields[label], "mono")
                fact("環境コード", fields["環境"])
                if audit:
                    basis = {"manual": "人による承認", "automatic": "自動承認"}
                    for label, value in (
                        ("実行時の公開版", row.get("spec_release_number")),
                        ("実行時のOpenAPI仕様バージョン", row.get("spec_api_version")),
                        ("利用権の承認根拠", basis.get(str(row.get("approval_basis")), "未記録")),
                    ):
                        fact(label, str(value) if value is not None else "未記録")
        if audit and (approval := row.get("approval_request_id")):
            with t.p():
                t.span("承認のリクエストID：")
                t.code(approval)
            btn("承認の業務操作履歴を開く", trace_lookup, approval, intent="view")
