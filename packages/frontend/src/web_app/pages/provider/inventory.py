"""提供するAPI画面の部品とルートを定義する。"""

from actions.catalog import load_catalog
from components.catalog import cards
from content.button_style import button_classes
from puepy import t
from routing.portal_navigation import go
from routing.screen_registry import Screen
from runtime.portal_ui import action


def register_link() -> None:
    """提供APIの一覧から新規登録に進むボタンを表示する。"""
    t.button(
        "APIを登録",
        type="button",
        classes=button_classes("view"),
        on_click=action(go, "register"),
        data_list_row="#/register",
    )


SCREENS = (
    Screen(
        "inventory",
        "提供するAPI",
        cards,
        load_catalog,
        group="APIを提供する",
        order=10,
        heading_action=register_link,
        examples={"register-link": register_link},
        primary_action="担当商品の詳細を開く。新規提供に限り登録へ進む。",
        purpose="自分が提供するAPIを一覧し、登録や編集に進みます。",
    ),
)
