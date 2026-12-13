"""兼務者が要対応と未読を見分け、許可された業務へ進む入口を描画する。"""

from collections.abc import Callable

from puepy import t
from runtime.portal_ui import ctx

from components.controls import link


def dashboard(visible_title: Callable[[str], str | None]) -> None:
    """対応件数を先に示し、兼務しても同じ申請一覧は一度だけ案内する。"""
    me = ctx["me"]
    tasks = visible_title("tasks")
    notices = visible_title("notifications")
    if tasks or notices:
        with t.section(classes="home-counts", aria_label="対応状況"):
            if tasks:
                with t.a(href="#/tasks?scope=actionable"):
                    t.span("要対応のタスク")
                    t.strong(str(ctx.get("actionable", 0)), id="home-actionable")
                    t.span("件")
            if notices:
                with t.a(href="#/notifications"):
                    t.span("未読の通知")
                    t.strong(str(ctx.get("badge", 0)), id="home-unread")
                    t.span("件")

    groups = {
        "利用する": [
            ("catalog", ""),
            ("mine", ""),
            ("console-history", "最近使ったAPI"),
            ("chat", "チャットでAPIを探す"),
            ("guide", ""),
        ]
    }
    if me["owners"]:
        groups["提供する"] = [("inventory", "提供するAPIの公開状況"), ("inbox", "")]
    management = []
    if me["admin"]:
        if not me["owners"]:
            management.append(("inbox", "公開審査"))
        management.extend(
            [
                ("members", ""),
                ("alerts", "利用件数のアラート"),
                ("inquiries?scope=incoming", "運営あての問い合わせ"),
                ("notifications/create", "通知を作成"),
            ]
        )
    groups["管理する"] = [*management, ("managed-grants", ""), ("audit-logs", "")]
    with t.div(classes="home-groups"):
        for title, entries in groups.items():
            visible = [
                (label or name, path)
                for path, label in entries
                if (name := visible_title(path.partition("?")[0]))
            ]
            if visible:
                with t.section():
                    t.h2(title)
                    for label, path in visible:
                        link(label, path)
