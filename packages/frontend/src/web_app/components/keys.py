"""キーの発行と管理欄を表示する。"""

from __future__ import annotations

from routing.portal_navigation import load
from runtime.portal_ui import ctx

from components import credential_views
from components.controls import btn, field


def keys_view() -> None:
    """キーの一覧と発行・失効操作を表示する。"""
    me = ctx["me"]
    directory = ctx["workspace"]
    names = {u["id"]: u["name"] for u in directory["units"]}
    projects = [(p, names.get(p, p)) for p in me["projects"]]
    personal = me.get("personal_project")
    if personal and personal not in {p for p, _ in projects}:
        projects.append((personal, "本人の利用申請"))
    credential_views.credentials_view(ctx, field, btn, load, projects)
