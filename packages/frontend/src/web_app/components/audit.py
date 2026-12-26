"""業務操作履歴の検索欄と一覧を表示する。"""

from __future__ import annotations

from actions.audit import audit_export_selection, audit_filter, audit_page, download_audit
from actions.logs import audit_return_selection
from content.access_log_display import local_time
from content.button_style import button_classes
from content.portal_labels import ACTIONS, DEVICE_TIME, LABEL
from puepy import t
from routing.audit_navigation import return_to_access_log
from runtime.portal_download import download_notice
from runtime.portal_ui import action, ctx

from components.controls import field
from components.list_layout import disclosure, download_button, result_table
from components.pagination import page_limit, pagination
from components.stop_reason import stop_reason_reference
from components.work_tabs import audit_tabs


def audit_search(request_id: str, selected_action: str) -> None:
    """照合条件とダウンロード操作を表示する。"""
    with t.form(classes="searchbar", on_submit=action(audit_filter)):
        field("リクエストID", "audit-id", text=request_id, placeholder="実行結果に表示されたID")
        field(
            "操作",
            "audit-action",
            options=[("", "すべての操作"), *ACTIONS.items()],
            text=selected_action,
        )
        t.button("絞り込む", type="submit", classes=button_classes("view"))


def audit_download_button() -> None:
    """条件に合う業務操作履歴を保存するボタンを表示する。"""
    download_button("業務監査をダウンロード", action(download_audit))


def audit_view() -> None:
    """検索結果とページ移動を表示する。"""
    audit_tabs("audit")
    with t.div(classes="list-tools operation-history-tools"):
        with disclosure(
            "検索条件", status="絞り込み中" if ctx["audit_id"] or ctx["audit_action"] else ""
        ):
            audit_search(ctx["audit_id"], ctx["audit_action"])
        audit_download_button()
        if audit_return_selection() is not None:
            t.button(
                "同じIDでアクセスログに戻る",
                type="button",
                classes=button_classes("view"),
                on_click=action(return_to_access_log),
            )
    if ctx["audit_id"]:
        t.p(
            f"照合中のリクエストID：{ctx['audit_id']}。利用申請の承認や公開審査は、実行とは別のIDで検索します。",
            classes="audit-correlation-note",
        )
    if notice := download_notice(ctx.get("audit_download_notice"), audit_export_selection()):
        entry = audit_return_selection()
        access = (
            download_notice(ctx.get("access_download_notice"), (entry.reader, entry.period, entry.trace))
            if entry is not None
            else ""
        )
        if access and entry is not None:
            with t.section(aria_label="同じ実行IDのダウンロード結果"):
                t.p("対象リクエストID：" + entry.trace)
                t.p(access, role="status")
                t.p(notice, role="status")
                t.p("ブラウザーへの受け渡しを示します。端末への保存完了は確認していません。")
        else:
            t.p(notice, role="status")
    if not ctx["rows"]:
        t.p("条件に一致する記録はありません。", classes="empty")
    else:
        with result_table(
            "業務操作履歴一覧",
            (f"記録時刻（{DEVICE_TIME}）", "操作", "実行者", "対象", "詳細", "リクエストID"),
        ):
            for row in ctx["rows"][:30]:
                with t.tr():
                    t.td(local_time(row["at"]), title=row["at"])
                    with t.td():
                        t.strong(ACTIONS.get(row["action"], row["action"]))
                        t.div(row["action"], classes="mono")
                    t.td(row["actor"])
                    with t.td():
                        t.div("提供元 " + row["owner"])
                        t.div(row["project"] + " " + LABEL.get(row["environment"], ""))
                        t.div("API " + row["asset_id"], classes="mono")
                        if row.get("target_subject"):
                            t.div("対象利用者 " + row["target_subject"], classes="mono")
                    with t.td():
                        t.span(row["detail"])
                        me = ctx.get("me") or {}
                        global_audit = me.get("admin") or me.get("auditor")
                        if row["action"] == "invoke.suspend" and global_audit:
                            stop_reason_reference("asset", row["asset_id"], row["request_id"])
                        if row["action"] == "unit.stop" and (
                            global_audit or row["project"] in me.get("leads", ())
                        ):
                            stop_reason_reference("unit", row["project"], row["request_id"])
                    t.td(row["request_id"], classes="mono")
    rows = ctx["rows"]
    offset = ctx["audit_offset"]
    pagination(
        "業務操作履歴のページ",
        (offset + 29) // 30 + 1,
        page_limit(offset, 30, len(rows) > 30, getattr(rows, "total", None)),
        lambda n: audit_page((n - 1) * 30),
        previous="新しい記録",
        following="以前の記録",
    )
