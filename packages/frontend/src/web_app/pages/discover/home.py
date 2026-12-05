"""ログイン後の作業入口を、現在の利用者に許された画面から組み立てる。"""

from components.controls import link
from puepy import t
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


def dashboard() -> None:
    """兼務する役割の作業を並べ、本人向けの通知件数を示す。"""
    me = ctx["me"]
    allowed = set(me["allowed_screens"])
    groups = [
        (
            "利用する",
            [
                ("APIカタログ", "catalog"),
                ("自分の申請", "mine"),
                ("最近使ったAPI", "console-history"),
                ("チャットでAPIを探す", "chat"),
            ],
        ),
        (
            "対応する",
            [
                (f"要対応のタスク（{ctx.get('actionable', 0)}件）", "tasks?scope=actionable"),
                (f"通知（未読{ctx.get('badge', 0)}件）", "notifications"),
            ],
        ),
    ]
    if me["owners"]:
        groups.append(("提供する", [("提供するAPIの公開状況", "inventory"), ("受信した申請", "inbox")]))
    if me["admin"]:
        groups.append(
            (
                "管理する",
                [
                    ("公開審査", "inbox"),
                    ("利用件数のアラート", "alerts"),
                    ("運営あての問い合わせ", "inquiries?scope=incoming"),
                    ("通知を作成", "notifications/create"),
                ],
            )
        )
    for title, entries in groups:
        visible = [(label, path) for label, path in entries if path.partition("?")[0] in allowed]
        if visible:
            with t.section(classes="box"):
                t.h2(title)
                with t.ul():
                    for label, path in visible:
                        with t.li():
                            link(label, path)


SCREENS = (
    Screen(
        "home",
        "ホーム",
        dashboard,
        group="APIを探す",
        order=15,
        purpose="利用・提供・管理の作業と、自分の通知を確認します。",
    ),
)
