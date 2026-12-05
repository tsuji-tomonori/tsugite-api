"""プロジェクト詳細画面の部品とルートを定義する。"""

from actions.workspace import load_workspace
from components.workspace import page_title, view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "projects/",
        page_title,
        view,
        load_workspace,
        parent="projects",
        purpose="選んだプロジェクトの情報と所属状況を確認します。",
    ),
)
