"""部署の作成画面を組み立てる。"""

from actions.workspace import load_workspace
from components.workspace import page_title, view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "departments/create",
        page_title,
        view,
        load_workspace,
        parent="departments",
        purpose="新しい部署の情報を入力して登録します。",
    ),
)
