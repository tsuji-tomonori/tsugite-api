"""APIキーの発行条件を入力する画面を定義する。"""

from apis import organization as organization_api
from components.controls import btn, field, link
from components.credential_views import creation_form
from components.keys import key_projects
from routing.portal_navigation import go
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_projects(_page: str) -> None:
    """発行先の表示名を取得する。"""
    ctx["workspace"] = await organization_api.workspace()


async def show_keys() -> None:
    """発行結果を一覧で表示する。"""
    await go("keys")


def create_key() -> None:
    """発行を中止するリンクと入力欄を表示する。"""
    link("キャンセル", "keys", button=True)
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
