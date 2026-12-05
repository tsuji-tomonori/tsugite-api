"""プロジェクト一覧画面の部品とルートを定義する。"""

from actions.workspace import load_workspace
from components.workspace import list_heading
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "projects",
        "プロジェクト",
        lambda: list_heading("projects"),
        load_workspace,
        group="組織・管理",
        order=20,
        own_heading=True,
        purpose="プロジェクトを一覧し、対象を選んで詳細を開きます。",
    ),
)
