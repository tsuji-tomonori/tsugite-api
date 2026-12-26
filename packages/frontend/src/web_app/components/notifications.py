"""通知の配信フォームと受信一覧を表示する。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from actions.management_targets import target_options
from actions.notifications import GLOBAL_AUDIENCE, more_notices, read_notice, send_notice
from content.access_log_display import local_time
from content.button_style import button_classes
from js import document
from puepy import t
from runtime.portal_ui import ctx, viewer

from components.controls import btn, field, link
from components.list_layout import result_table
from components.pagination import page_limit, pagination
from components.work_tabs import destination_list, route_tabs


def notice_form(me: dict[str, Any], targets: Sequence[tuple[str, str]]) -> None:
    """閲覧者に応じた送信先の選択欄を描画する。"""
    if me["admin"]:
        names = me.get("known_project_labels", {})
        destinations = [("*", GLOBAL_AUDIENCE)] + [(p, names.get(p, p)) for p in me["known_projects"]]
        field_id = "notify-project"
    else:
        destinations = list(targets)
        field_id = "notify-target"

    current = destinations[0][0] if destinations else ""
    labels = dict(destinations)

    def review(key: str) -> None:
        document.getElementById("notice-audience").textContent = labels.get(key, "")

    with t.div(classes="work-pair destination-layout"):
        choose = destination_list(
            "配信先",
            field_id,
            [
                (key, "全利用者", "所属プロジェクトを問わない") if key == "*" else (key, name, "")
                for key, name in destinations
            ],
            current,
            on_select=review,
        )
        with t.section(classes="work-panel destination-form"):
            t.h2("新しい通知", data_icon="bell")
            if me["admin"]:
                field("送信先", "notify-project", options=destinations, text=current, on_change=choose)
            else:
                field(
                    "送信先のAPIと利用プロジェクト",
                    "notify-target",
                    options=destinations,
                    text=current,
                    on_change=choose,
                )
            field("件名", "notify-title")
            field("お知らせ本文", "notify-body", textarea=True)
            with t.p(classes="info-line notice-summary", aria_live="polite"):
                t.span("配信先　")
                t.strong(labels.get(current, ""), id="notice-audience")
                if not me["admin"]:
                    t.span("環境で宛先は絞りません。")
            with t.div(classes="btn-grouping destination-actions"):
                link("キャンセル", "notifications", button=True)
                btn("通知を送信", send_notice, intent="execute")


def create_link() -> None:
    """通知を作成する画面への入口を表示する。"""
    link("利用者に通知を送る", "notifications/create", button=True)


def notices_view() -> None:
    """受信通知・既読操作・配信欄を表示する。"""
    me = ctx["me"]
    rows = ctx["notices"]["items"]
    if (receipt := ctx.get("notice_receipt")) and receipt[0] == viewer():
        _, notice_id, project_label, asset_label = receipt
        with t.section(aria_label="通知の送信結果"):
            t.h2("通知の送信結果")
            t.p("通知ID " + notice_id)
            t.p("配信範囲：" + project_label)
            if asset_label:
                t.p("商品：" + asset_label)
                t.p("環境で宛先は絞りません。")
    with t.div(classes="list-tools"), t.div(classes="btn-grouping"):
        t.span(f"未読通知 {ctx.get('badge', 0)}件")
        t.a(f"自分が対応できるタスク {ctx.get('actionable', 0)}件", href="#/tasks?scope=actionable")
        t.a("タスクボードを開く", href="#/tasks", classes=button_classes("view"))
        if me["admin"] or me["owners"] and ctx.get("targets"):
            create_link()
    if not rows:
        t.p("届いている通知はありません。", classes="empty")
    else:
        with result_table("通知一覧", ("件名・本文", "状態", "通知日時", "送信者", "宛先", "操作")):
            for n in rows:
                with t.tr():
                    with t.td():
                        t.strong(n["title"])
                        t.div(n["body"])
                        if n.get("asset_id"):
                            t.a("関連するAPIを開く", href="#/api/" + n["asset_id"])
                    t.td("未読" if n["unread"] else "既読")
                    t.td(local_time(n["at"]), title=n["at"])
                    t.td(n["sender"])
                    t.td(GLOBAL_AUDIENCE if n["project"] == "*" else n["project"])
                    with t.td():
                        if n["unread"]:
                            btn("既読にする", read_notice, n["id"], intent="execute")
    offset = ctx.get("notice_offset", 0)
    pagination(
        "通知のページ",
        (offset + 29) // 30 + 1,
        page_limit(offset, 30, len(rows) == 30, ctx["notices"].get("total")),
        lambda n: more_notices((n - 1) * 30),
        previous="新しい通知",
        following="以前の通知",
    )


def notice_create() -> None:
    """一覧へ戻るリンクと入力欄を表示する。"""
    route_tabs(
        "通知の表示",
        "notifications/create",
        (
            ("notifications/create", "新しい配信"),
            ("notifications", "受信した通知"),
        ),
    )
    me = ctx["me"]
    if me["admin"] or me["owners"] and ctx.get("targets"):
        notice_form(me, target_options())
    else:
        t.p("通知を送信できる宛先がありません。")
        link("キャンセル", "notifications", button=True)
