"""通知の配信フォームと受信一覧を表示する。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from actions.management_targets import target_options
from actions.notifications import more_notices, read_notice, send_notice
from content.access_log_display import local_time
from content.button_style import button_classes
from puepy import t
from runtime.portal_ui import ctx

from components.controls import btn, field
from components.list_layout import disclosure, result_table
from components.pagination import page_limit, pagination


def notice_form(
    me: dict[str, Any], targets: Sequence[tuple[str, str]], *, expanded: bool = False
) -> None:
    """閲覧者に応じた送信先の選択欄を描画する。"""
    with disclosure("利用者に通知を送る", expanded=expanded):
        if me["admin"]:
            names = me.get("known_project_labels", {})
            field(
                "送信先",
                "notify-project",
                options=[("*", "全プロジェクト")] + [(p, names.get(p, p)) for p in me["known_projects"]],
            )
        else:
            field("送信先のAPIと利用プロジェクト", "notify-target", options=targets)
        field("件名", "notify-title")
        field("お知らせ本文", "notify-body", textarea=True)
        btn("通知を送信", send_notice, intent="execute")


def notices_view() -> None:
    """受信通知・既読操作・配信欄を表示する。"""
    me = ctx["me"]
    rows = ctx["notices"]["items"]
    with t.div(classes="list-tools"):
        t.a("タスクボードを開く", href="#/tasks", classes=button_classes("view"))
        if me["admin"] or me["owners"] and ctx.get("targets"):
            notice_form(me, target_options())
    if not rows:
        t.p("届いている通知はありません。", classes="empty")
    else:
        with result_table("通知一覧", ("件名・本文", "状態", "通知日時", "送信者", "宛先", "操作")):
            for n in rows:
                with t.tr():
                    with t.td():
                        t.strong(n["title"])
                        t.div(n["body"])
                    t.td("未読" if n["unread"] else "既読")
                    t.td(local_time(n["at"]), title=n["at"])
                    t.td(n["sender"])
                    t.td(n["project"])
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
