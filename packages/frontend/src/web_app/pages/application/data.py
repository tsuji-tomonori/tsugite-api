"""対象商品の申請条件を読み込む。"""

from __future__ import annotations

from urllib.parse import parse_qs

from apis import products as products_api
from js import window
from runtime.portal_ui import ctx


async def load_application(page: str) -> None:
    """対象商品の申請条件を読み込む。"""
    ctx["application_env"] = parse_qs(
        str(getattr(getattr(window, "location", None), "hash", "")).partition("?")[2]
    ).get("env", [""])[0]
    ctx["detail"] = None
    ctx["detail"] = await products_api.asset(page.split("/", 1)[1])
