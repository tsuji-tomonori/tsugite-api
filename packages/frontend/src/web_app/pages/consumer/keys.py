"""APIキー画面の部品とルートを定義する。"""

from __future__ import annotations

import asyncio

from apis import access as access_api
from apis import organization as organization_api
from components import credential_views
from components.controls import btn, field
from components.keys import keys_view
from content import guide_examples as example
from routing.portal_navigation import load
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_keys(_page: str) -> None:
    """所属・キー・対象商品を読み込む。"""
    ctx["workspace"] = await organization_api.workspace()
    ctx["keys"], ctx["key_assets"] = await asyncio.gather(access_api.keys(), access_api.key_assets())


def example_list(mode: str = "bearer") -> None:
    """ガイドに発行済みのキーを表示する。"""
    credential_views.credentials_view(
        {
            "me": example.USER,
            "workspace": {"admin": False, "leads": []},
            "keys": [{**example.CREDENTIAL, "mode": mode}],
        },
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
            "credential-project": lambda: credential_views.creation_form(
                {"me": example.USER}, field, btn, load, example.PROJECTS
            ),
            "credential": lambda: credential_views.render_form(
                {"me": example.USER}, example.PROJECT["id"], example.OPTIONS, field, btn, load
            ),
            "rotate": example_list,
            "app-key": lambda: example_list("app"),
        },
        purpose="発行済みのAPIキーや認証情報を一覧し、更新や失効を管理します。",
    ),
)
