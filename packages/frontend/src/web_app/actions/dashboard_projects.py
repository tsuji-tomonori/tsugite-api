"""本人が選んだ所属先の利用状況を既存のAPIから取得する。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from apis import access as access_api
from apis import activity as activity_api
from apis import organization as organization_api
from apis.client import ResponseError
from components import workspace_views as directory
from routing.portal_navigation import load
from runtime.portal_ui import ctx, route, value, viewer


@dataclass(frozen=True)
class ProjectDashboard:
    """選択した本人・所属・期間について取得できた情報。"""

    subject: str
    options: tuple[tuple[str, str], ...] | None = None
    project: str = ""
    period: tuple[str, str] = ("", "")
    metrics: dict[str, Any] | None = None
    requests: list[dict[str, Any]] | None = None
    logs: list[dict[str, Any]] | None = None
    entitlements: dict[str, Any] | None = None


def can_filter_dashboard(user: dict[str, Any]) -> bool:
    """通常の利用者にだけ所属先で絞る入口を出す。"""
    projects = set(user.get("projects", ()))
    return bool(
        user.get("subject")
        and projects
        and not (
            user.get("admin")
            or user.get("auditor")
            or user.get("leads")
            or user.get("targets")
            or set(user.get("owners", ())) - projects
        )
    )


def current_project_dashboard() -> ProjectDashboard | None:
    """別の利用者が取得した画面状態は描画に渡さない。"""
    state = ctx.get("dashboard_project")
    if (
        isinstance(state, ProjectDashboard)
        and state.subject == viewer()
        and route() == "dashboard"
        and can_filter_dashboard(ctx.get("me") or {})
    ):
        return state
    return None


def project_options(user: dict[str, Any], workspace: dict[str, Any]) -> tuple[tuple[str, str], ...]:
    """公開された名称ではなく、現在有効な本人の所属先だけを選択肢にする。"""
    own = set(user["projects"]) & set(workspace["my_units"])
    by_id = {row["id"]: row for row in workspace["units"]}
    names = directory.unit_paths(by_id)
    return tuple(
        sorted(
            (
                (key, names[key])
                for key in own & by_id.keys()
                if by_id[key]["kind"] == "project"
                and not any(row["stopped"] for row in directory.ancestors(by_id[key], by_id))
            ),
            key=lambda item: (item[1], item[0]),
        )
    )


async def select_dashboard_project() -> None:
    """本人の一時的な選択を更新し、所属と各情報を再取得する。"""
    user = ctx.get("me") or {}
    if not can_filter_dashboard(user):
        return
    state = current_project_dashboard()
    project = value("dashboard-project") if state and state.options else ""
    ctx["dashboard_project_choice"] = (user["subject"], project)
    await load()


async def close_project_dashboard() -> None:
    """絞り込みを解除して従来の利用状況に戻る。"""
    ctx.pop("dashboard_project_choice", None)
    await load()


async def load_project_dashboard(page: str) -> bool:
    """本人の選択があるときだけ、同じUTC期間で独立した情報を取得する。"""
    user = ctx.get("me") or {}
    choice = ctx.get("dashboard_project_choice")
    if not can_filter_dashboard(user) or not choice or choice[0] != user["subject"]:
        ctx.pop("dashboard_project_choice", None)
        return False
    subject, requested = choice
    marker = object()
    ctx["dashboard_project_load"] = marker

    def current() -> bool:
        return (
            ctx.get("dashboard_project_load") is marker
            and route() == page
            and viewer() == subject
            and can_filter_dashboard(ctx.get("me") or {})
        )

    try:
        workspace = await organization_api.workspace()
    except ResponseError as exc:
        if current():
            if exc.status == 401:
                raise
            ctx["dashboard_project"] = ProjectDashboard(subject)
        return True
    if not current():
        return True
    options = project_options(ctx["me"], workspace)
    if not options:
        ctx["dashboard_project"] = ProjectDashboard(subject, options)
        return True
    project = requested if requested in dict(options) else options[0][0]
    ctx["dashboard_project_choice"] = (subject, project)
    now = datetime.now(UTC)
    start, end = (now - timedelta(hours=24)).isoformat(), now.isoformat()
    params = {"project": project, "start": start, "end": end}
    metrics, requests, logs, entitlements = await asyncio.gather(
        activity_api.metrics({**params, "minutes": 60}),
        access_api.requests(),
        activity_api.logs({**params, "scope": "personal", "limit": 4}),
        activity_api.active_access_right_count(project),
        return_exceptions=True,
    )
    if not current():
        return True
    for result in (metrics, requests, logs, entitlements):
        if isinstance(result, ResponseError) and result.status == 401:
            raise result
    ctx["dashboard_project"] = ProjectDashboard(
        subject,
        options,
        project,
        (start, end),
        metrics if isinstance(metrics, dict) else None,
        [row for row in requests if row["project"] == project] if isinstance(requests, list) else None,
        logs if isinstance(logs, list) else None,
        entitlements if isinstance(entitlements, dict) else None,
    )
    return True
