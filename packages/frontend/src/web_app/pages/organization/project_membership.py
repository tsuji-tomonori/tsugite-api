"""プロジェクトの所属設定画面を組み立てる。"""

from actions.workspace import load_workspace
from components.workspace import affiliation_panel, page_title, view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "projects/member/",
        page_title,
        lambda: view(affiliation_panel),
        load_workspace,
        parent="projects",
        purpose="選んだプロジェクトの利用者の所属と役割を設定します。",
    ),
)
