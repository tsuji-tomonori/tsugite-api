"""利用申請画面の部品とルートを定義する。"""

from __future__ import annotations

from apis import products as products_api
from components.application import application_page, application_panel
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import ctx, route_params


async def load_application(page: str) -> None:
    """対象商品の申請条件を読み込む。"""
    ctx["application_env"] = route_params().get("env", "")
    ctx["detail"] = None
    ctx["detail"] = await products_api.asset(page.split("/", 1)[1])


SCREENS = (
    Screen(
        "apply/",
        "利用申請",
        application_page,
        load_application,
        parent="catalog",
        examples={"apply": lambda: application_panel(example.ASSET, example.USER)},
    ),
)
