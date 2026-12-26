"""ユーザーを追加画面を定義する。"""

from apis import organization as organization_api
from apis.client import ResponseError
from components.members import invite_form
from components.work_tabs import member_tabs
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_projects(_page: str) -> None:
    """招待時に選択できる所属先を取得する。"""
    me = ctx["me"]
    projects = (await organization_api.members(""))["projects"]
    try:
        workspace = await organization_api.workspace()
    except ResponseError:
        workspace = {}
    if ctx.get("me") is me:
        ctx["invite_projects"] = projects
        ctx["invite_project_names"] = {
            u["id"]: u["name"] for u in workspace.get("units", ()) if u["id"] in projects
        }


def member_invite() -> None:
    """一覧へ戻るリンクと入力欄を表示する。"""
    member_tabs("members?scope=all")
    invite_form(ctx["invite_projects"], ctx.get("invite_project_names"))


SCREENS = (
    Screen(
        "members/create",
        "ユーザーを追加",
        member_invite,
        load_projects,
        parent="members",
        purpose="新しい利用者の情報を入力してポータルに招待します。",
    ),
)
