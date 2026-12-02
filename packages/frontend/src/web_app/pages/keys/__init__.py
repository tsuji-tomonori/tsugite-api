"""APIキー画面の部品とルートを定義する。"""

from components import credential_views
from components.controls import btn, field
from components.keys import keys_view
from content import guide_examples as example
from routing.portal_navigation import load
from routing.screen_registry import Screen

from .data import load_keys


def example_list(mode: str = "bearer") -> None:
    """ガイドに発行済みのキーを表示する。"""
    credential_views.credentials_view(
        {
            "me": example.USER,
            "workspace": {"admin": False, "leads": []},
            "keys": [{**example.CREDENTIAL, "mode": mode}],
        },
        field,
        btn,
        load,
        example.PROJECTS,
    )


SCREENS = (
    Screen(
        "keys",
        "APIキー",
        keys_view,
        load_keys,
        group="APIを使う",
        order=20,
        examples={
            "keys": example_list,
            "credential": lambda: credential_views.render_form(
                {"me": example.USER}, example.PROJECT["id"], example.OPTIONS, field, btn, load
            ),
            "rotate": example_list,
            "app-key": lambda: example_list("app"),
        },
    ),
)
