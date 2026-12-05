"""キーの発行と管理欄を表示する。"""

from __future__ import annotations

from routing.portal_navigation import load
from runtime.portal_ui import ctx

from components import credential_views
from components.controls import btn


def key_projects() -> list[tuple[str, str]]:
    """本人がキーを発行できるプロジェクトを返す。"""
    me = ctx["me"]
    directory = ctx["workspace"]
    names = {u["id"]: u["name"] for u in directory["units"]}
    projects = [(p, names.get(p, p)) for p in me["projects"]]
    personal = me.get("personal_project")
    if personal and personal not in {p for p, _ in projects}:
        projects.append((personal, "本人の利用申請"))
    return projects


def keys_view() -> None:
    """発行済みのキーを一覧表示する。"""
    credential_views.credentials_view(ctx, btn, load, key_projects())
