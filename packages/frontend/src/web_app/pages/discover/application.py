"""利用申請画面の部品とルートを定義する。"""

from __future__ import annotations

from apis import access as access_api
from apis import products as products_api
from components.application import application_page, application_panel
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import ctx, route_params


async def load_application(page: str) -> None:
    """対象商品の申請条件を読み込む。"""
    ctx["application_env"] = route_params().get("env", "")
    ctx["detail"] = None
    key = page.split("/", 1)[1]
    asset = await products_api.asset(key)
    rights = await access_api.asset_requests(key)
    ctx["rights"] = rights
    ctx["detail"] = asset
    ctx.pop("reapply_source", None)
    if previous := route_params().get("reapply"):
        ctx["reapply_source"] = next(
            (
                row
                for row in rights
                if row["id"] == previous
                and row["asset_id"] == key
                and row["status"] == "rejected"
                and (row.get("applicant") or row.get("subject")) == ctx["me"]["subject"]
                and row["project"] in {*ctx["me"]["projects"], ctx["me"]["personal_project"]}
                and row["environment"] in asset["environments"]
            ),
            {},
        )


SCREENS = (
    Screen(
        "apply/",
        "利用申請",
        application_page,
        load_application,
        parent="catalog",
        examples={"apply": lambda: application_panel(example.ASSET, example.USER)},
        purpose="利用する環境と目的を指定して、APIの利用を申請します。",
    ),
)
