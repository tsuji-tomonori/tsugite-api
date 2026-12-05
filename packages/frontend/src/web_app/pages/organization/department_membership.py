"""部署の所属設定画面を組み立てる。"""

from actions.workspace import load_workspace
from components.workspace import affiliation_panel, page_title, view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "departments/member/",
        page_title,
        lambda: view(affiliation_panel),
        load_workspace,
        parent="departments",
        purpose="選んだ部署の利用者の所属と役割を設定します。",
    ),
)
