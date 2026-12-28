"""本人に許可された業務への近道を左メニューに並べる。"""

from typing import Any

from puepy import t
from routing.portal_navigation import go
from runtime.portal_ui import action, ctx, route, route_params

from components.guide_video import video_button

SECTIONS = (
    (
        "利用する",
        (
            ("catalog", "カタログ", "grid"),
            ("tasks", "タスク", "clipboard"),
            ("console", "APIクライアント", "code"),
            ("keys", "認証情報", "key"),
            ("logs", "アクセスログ", "history"),
        ),
    ),
    (
        "提供する",
        (
            ("inventory", "提供商品", "box"),
            ("inbox", "届いた申請", "clipboard"),
            ("managed-grants", "利用権限の管理", "shield"),
            ("alerts", "アラート", "bell"),
        ),
    ),
    (
        "ワークスペース",
        (
            ("projects", "プロジェクト", "team"),
            ("dashboard", "利用状況", "chart"),
        ),
    ),
    (
        "管理する",
        (
            ("members", "利用者・組織", "team"),
            ("inbox?settings=publication", "公開条件", "transfer"),
            ("notifications/create", "通知配信", "bell"),
            ("audit-logs", "監査履歴", "shield"),
        ),
    ),
    (
        "",
        (
            ("guide", "使い方ガイド", "book"),
            ("chat", "チャットで相談", "chat"),
        ),
    ),
)


async def open_section_link(path: str) -> None:
    """子項目から移動し、移動先の主見出しにフォーカスを移す。"""
    await go(path, focus_heading=True)


def shortcuts(user: dict[str, Any], active: str, group: str, screen: str = "") -> None:
    """業務の先頭と関連画面で同じ選択状態を示し、未許可の入口は作らない。"""
    permitted = set(user.get("allowed_screens", ()))
    provider = user.get("targets") or set(user.get("owners", ())) - set(user.get("projects", ()))
    if user.get("admin") and "inbox" in permitted:
        permitted.add("inbox?settings=publication")
    else:
        permitted.discard("notifications/create")
    if active == "inbox" and route_params().get("settings") == "publication" and user.get("admin"):
        active = "inbox?settings=publication"
    elif active == "notifications" and route() == "notifications/create":
        active = "notifications/create"
    elif group == "タスク" and active != "notifications":
        active = "tasks"
    elif active == "audit":
        active = "audit-logs"
    elif active in ("departments", "metadata"):
        active = "members"
    if not provider and active not in ("inventory", "inbox"):
        permitted.difference_update(("inventory", "inbox"))
    if not (provider or user.get("leads")):
        for path in ("managed-grants", "alerts"):
            if path != active:
                permitted.discard(path)
    for heading, entries in SECTIONS:
        visible = [(path, title, icon) for path, title, icon in entries if path in permitted]
        if visible:
            with t.div(classes="rail-quick" if heading else "rail-quick rail-support"):
                if heading:
                    t.strong(heading)
                for path, title, icon in visible:
                    with t.a(
                        href="#/" + path,
                        classes="icon-link",
                        data_icon=icon,
                        aria_current="location" if path == active else "false",
                        on_click=action(open_section_link, path),
                    ):
                        t.span(title)
                        if path == "tasks":
                            count = ctx.get("actionable", 0)
                            t.strong(str(count) if count else "", id="task-count", aria_hidden="true")
                    if path == "guide" and screen and not screen.startswith("guide"):
                        video_button("この画面の動画", user=user, route=screen)
