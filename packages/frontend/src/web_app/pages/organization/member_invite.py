"""ユーザーを追加画面を定義する。"""

from apis import organization as organization_api
from components.controls import link
from components.members import invite_form
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_projects(_page: str) -> None:
    """招待時に選択できる所属先を取得する。"""
    ctx["invite_projects"] = (await organization_api.members(""))["projects"]


def member_invite() -> None:
    """一覧へ戻るリンクと入力欄を表示する。"""
    link("キャンセル", "members", button=True)
    invite_form(ctx["invite_projects"])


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
