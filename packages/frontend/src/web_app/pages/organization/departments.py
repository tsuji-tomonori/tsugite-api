"""部署一覧画面の部品とルートを定義する。"""

from actions.workspace import load_workspace
from components.workspace import page_title, view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "departments",
        "部署",
        view,
        load_workspace,
        group="組織・管理",
        order=10,
        heading=page_title,
        purpose="部署を一覧し、対象を選んで詳細を開きます。",
    ),
)
