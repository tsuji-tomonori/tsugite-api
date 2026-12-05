"""部署一覧画面の部品とルートを定義する。"""

from actions.workspace import load_workspace
from components.workspace import monitor_link, usage_settings, view
from components.workspace_members import affiliation_editor
from components.workspace_views import list_view, unit_editor
from content import guide_examples as example
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "workspace",
        "部署一覧",
        view,
        load_workspace,
        parent="departments",
        examples={
            "department-list": lambda: list_view(
                "departments", "部署", "department", {"my_units": [], "admin": True}, {}, {}, 1
            ),
            "unit": lambda: unit_editor("departments", "department", "部署", {}, {}),
            "monitor": lambda: monitor_link("projects", example.PROJECT["id"]),
            "stopped": lambda: usage_settings(
                {**example.PROJECT, "stopped": True}, {"me": example.USER}
            ),
            "limits": lambda: usage_settings(example.PROJECT, example.LIMIT),
            "suspend": lambda: usage_settings(example.PROJECT, {"me": example.USER}),
            "organization": lambda: affiliation_editor(
                "projects", example.PROJECT, {"users": [example.USER], "memberships": []}, None, draft={}
            ),
        },
        purpose="部署を一覧し、対象の部署を選んで詳細を開きます。",
    ),
)
