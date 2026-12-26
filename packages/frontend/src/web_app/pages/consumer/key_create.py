"""APIキーの発行条件を入力する画面を定義する。"""

from apis import access as access_api
from apis import organization as organization_api
from apis.client import ResponseError
from components.controls import btn, field
from components.credential_views import creation_form
from components.keys import key_projects
from routing.portal_navigation import go
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_projects(_page: str) -> None:
    """発行先の表示名を取得する。"""
    me = ctx["me"]
    subject = me["subject"]
    workspace = await organization_api.workspace()
    if ctx.get("me") is not me:
        return
    ctx["workspace"] = workspace
    if not (projects := key_projects()):
        return
    project = projects[0][0]
    try:
        data = await access_api.options(project)
    except ResponseError:
        # 最初の所属先を取得できなくても、別の発行先を選び直せる。
        return
    if ctx.get("me") is me:
        ctx["credential_options"] = {"owner": subject, "project": project, "data": data}


async def show_keys() -> None:
    """発行結果を一覧で表示する。"""
    await go("keys")


def create_key() -> None:
    """発行を中止するリンクと入力欄を表示する。"""
    creation_form(ctx, field, btn, show_keys, key_projects())


SCREENS = (
    Screen(
        "keys/create",
        "APIキーを作成",
        create_key,
        load_projects,
        parent="keys",
        clear_on_load=("credential_options",),
        purpose="利用先や有効期限などを指定してAPIキーや認証情報を作成します。",
    ),
)
