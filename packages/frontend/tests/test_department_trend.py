"""担当部署のUTC時系列を、確認できた0件と取得できない値に分ける。"""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_people_support import content, unit

Module = Callable[[str], ModuleType]
END = datetime(2026, 12, 22, 13, 14, tzinfo=UTC)
START = datetime(2026, 12, 21, 14, tzinfo=UTC)


def test_department_trend_checks_complete_ordered_utc_hours(portal_module: Module) -> None:
    """欠落・重複・非UTCの曖昧な時間や無効件数を0で埋めず全体を未確認にする。"""
    department = portal_module("actions.department_trend")
    assert department.period(END) == (START, END)
    rounded_end = END.replace(minute=0)
    assert department.period(rounded_end) == (START - timedelta(hours=1), rounded_end)
    points = [
        {"at": (START + timedelta(hours=index)).isoformat(), "calls": 0, "errors": 0}
        for index in range(24)
    ]
    body = {"start": START.isoformat(), "end": END.isoformat(), "minutes": 60, "points": points}
    assert department.read_trend(body, START, END) == (
        START,
        END,
        tuple((START + timedelta(hours=index), 0, 0) for index in range(24)),
    )
    for bad in (
        None,
        {**body, "minutes": 15},
        {**body, "points": points[:-1]},
        {**body, "points": [points[1], *points[1:]]},
        {**body, "points": [None, *points[1:]]},
        {**body, "points": [{**points[0], "at": "2026-12-21T14:00"}, *points[1:]]},
        {**body, "points": [{**points[0], "at": "invalid"}, *points[1:]]},
        {**body, "points": [{**points[0], "errors": 1}, *points[1:]]},
        {**body, "points": [{**points[0], "calls": False}, *points[1:]]},
        {**body, "start": (START + timedelta(hours=1)).isoformat()},
    ):
        assert department.read_trend(bad, START, END) is None


def test_department_trend_distinguishes_unavailable_and_records(portal_module: Module) -> None:
    """取得失敗、確認できた0件、記録のある枠のUTC時刻と件数を別々に表示する。"""
    trend = portal_module("components.department_trend")
    assert "利用実績を取得できません" in content(render(trend.trend_chart, None)[1])
    assert "呼び出しはありません" in content(
        render(trend.trend_chart, (START, END, ((START, 0, 0),)))[1]
    )
    _, dom = render(trend.trend_chart, (START, END, ((START, 6, 2), (END, 3, 0))))
    assert "2026-12-21 14:00 UTC · 6 件" in content(dom)
    assert [
        [content(cell) for cell in row.getElementsByTagName("td")]
        for row in dom.getElementsByTagName("tbody")[0].getElementsByTagName("tr")
    ] == [["6", "2"], ["3", "0"]], "[department-utc-call-count]"


def test_department_scope_counts_only_direct_known_members(portal_module: Module) -> None:
    """担当部署と配下の直接所属だけを表示し、読めない名簿を0人としない。"""
    screen = portal_module("components.department_trend")
    main = unit("dept", "対象部署")
    child = unit("child", "直属の配下", parent="dept")
    project = unit("project", "配下の案件", "project", parent="child")
    outside = unit("outside", "範囲外部署")
    by_id = {row["id"]: row for row in (main, child, project, outside)}
    members = [
        {"unit_id": "dept", "subject": "self", "leader": True, "username": "担当本人"},
        {"unit_id": "child", "subject": "self"},
        {"unit_id": "child", "subject": "other", "leader": True, "username": "他者"},
        {"unit_id": "outside", "subject": "ignored"},
    ]
    _, dom = render(screen.scope_hierarchy, main, by_id, list(by_id), members, "self")
    rows = [content(row) for row in dom.getElementsByTagName("li")]
    assert "直接所属：1 人" in rows[0] and "部署リーダー（本人）：担当本人" in rows[0]
    assert "直接所属：2 人" in rows[1] and "他者" not in rows[1]
    assert "配下の案件" in rows[2] and len(rows) == 3
    _, missing = render(screen.scope_hierarchy, main, by_id, ["dept", "child"], None, "self")
    assert "直接所属：未確認" in content(missing) and "配下の案件" not in content(missing)
    _, empty = render(screen.scope_hierarchy, main, by_id, ["dept"], [], "self")
    assert "直接所属：0 人" in content(empty)


def test_department_trend_keeps_current_scope_when_read_fails(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """モニターで担当者だけのGETに限定し、失敗しても既存利用集計を残して他対象を再表示しない。"""
    actions = portal_module("actions.workspace")
    ui = portal_module("runtime.portal_ui")
    case: dict[str, Any] = {"route": "departments/monitor/dept", "admin": False, "subject": "leader"}
    monkeypatch.setattr(actions, "route", lambda: case["route"])
    monkeypatch.setattr(actions, "viewer", lambda: case["subject"])
    monkeypatch.setattr(actions, "location", lambda: ("departments", case["route"].split("/")[1:]))
    usage = {"unit_id": "dept", "calls": 7, "errors": 2}
    monkeypatch.setattr(actions.organization_api, "unit_usage", AsyncMock(return_value=usage))

    async def workspace() -> dict[str, object]:
        return {"units": [unit("dept", "対象部署")], "admin": case["admin"], "leads": ["dept"]}

    monkeypatch.setattr(actions.organization_api, "workspace", workspace)
    metric = AsyncMock(side_effect=actions.client.ResponseError("検証用の失敗", status=503))
    monkeypatch.setattr(actions.activity_api, "metrics", metric)
    asyncio.run(actions.load_workspace(case["route"]))
    assert ui.ctx["workspace_usage"] == usage and "workspace_department_trend" not in ui.ctx
    assert metric.await_args is not None
    assert metric.await_args.args[0]["unit"] == "dept" and metric.await_args.args[0]["minutes"] == 60
    case["admin"] = True
    asyncio.run(actions.load_workspace(case["route"]))
    metric.assert_awaited_once()

    async def leaves_selected_scope(_params: object) -> dict[str, object]:
        case["subject"] = "different-user"
        return {}

    case["admin"] = False
    monkeypatch.setattr(actions.activity_api, "metrics", leaves_selected_scope)
    asyncio.run(actions.load_workspace(case["route"]))
    assert "workspace_department_trend" not in ui.ctx
