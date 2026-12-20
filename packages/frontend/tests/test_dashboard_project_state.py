"""所属の選択と遅い応答を本人の画面状態に限定する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock

import pytest


def test_project_dashboard_ignores_older_person_and_project(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """先の所属の通信が後着しても、選択先やログインした別人の画面を置き換えない。"""
    actions = portal_module("actions.dashboard_projects")
    ctx = actions.ctx
    visible_roles = {"owners": ["one", "two"], "projects": ["one", "two"]}
    current_user = {**visible_roles, "subject": "first"}
    workspaces = {
        "first": {
            "my_units": ["one", "two", "stopped"],
            "units": [
                {"id": key, "name": key, "kind": "project", "parent": "", "stopped": key == "stopped"}
                for key in ("one", "two", "stopped", "public")
            ],
        },
        "next": {
            "my_units": ["one"],
            "units": [{"id": "one", "name": "one", "kind": "project", "parent": "", "stopped": False}],
        },
    }

    async def workspace() -> dict[str, Any]:
        return workspaces[ctx["me"]["subject"]]

    monkeypatch.setattr(actions, "route", lambda: "dashboard")
    monkeypatch.setattr(actions.organization_api, "workspace", workspace)
    monkeypatch.setattr(
        actions.access_api, "requests", AsyncMock(return_value=[{"project": "two"}, {"project": "one"}])
    )
    monkeypatch.setattr(actions.activity_api, "logs", AsyncMock(return_value=[]))

    async def active(project: str) -> dict[str, Any]:
        return {"active_count": 2 if project == "two" else 1, "as_of": "2026-12-20T00:00:00Z"}

    monkeypatch.setattr(actions.activity_api, "active_access_right_count", active)

    async def exercise() -> None:
        started, release = asyncio.Event(), asyncio.Event()

        async def metrics(params: dict[str, Any]) -> dict[str, Any]:
            if params["project"] == "one" and ctx["me"]["subject"] == "first":
                started.set()
                await release.wait()
            return {"project": params["project"], "subject": ctx["me"]["subject"]}

        monkeypatch.setattr(actions.activity_api, "metrics", metrics)
        ctx.update(me=current_user, dashboard_project_choice=("first", "one"))
        assert actions.project_options(
            {**current_user, "projects": ["one", "two", "stopped"]}, workspaces["first"]
        ) == (("one", "one"), ("two", "two"))
        for flag in ("admin", "auditor", "leads", "targets"):
            assert not actions.can_filter_dashboard({**current_user, flag: True})

        stale = asyncio.create_task(actions.load_project_dashboard("dashboard"))
        await started.wait()
        ctx["dashboard_project_choice"] = ("first", "two")
        await actions.load_project_dashboard("dashboard")
        selected = actions.current_project_dashboard()
        assert selected and selected.project == "two" and selected.requests == [{"project": "two"}]
        assert selected.entitlements["active_count"] == 2
        release.set()
        await stale
        assert actions.current_project_dashboard() is selected, "[dashboard-project-latest]"

        started.clear()
        release.clear()
        ctx["dashboard_project_choice"] = ("first", "one")
        stale = asyncio.create_task(actions.load_project_dashboard("dashboard"))
        await started.wait()
        ctx["me"] = {**visible_roles, "subject": "next"}
        assert actions.current_project_dashboard() is None
        assert not await actions.load_project_dashboard("dashboard")
        ctx["dashboard_project_choice"] = ("next", "two")
        await actions.load_project_dashboard("dashboard")
        person = actions.current_project_dashboard()
        assert person and (person.subject, person.project) == ("next", "one")
        assert person.entitlements["active_count"] == 1
        release.set()
        await stale
        assert actions.current_project_dashboard() is person, "[dashboard-person-latest]"

    asyncio.run(exercise())
