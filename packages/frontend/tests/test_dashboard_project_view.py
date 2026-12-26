"""所属別の利用状況で、取得済みの情報と調査先だけを表示することを確かめる。"""

import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_guide import PortalModule, profile, visible_text

PERIOD = ("2026-02-11T00:15:00Z", "2026-02-12T00:15:00Z")
OPTIONS = (("finance", "会計"),)


def project_page(portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch) -> None:
    """本人が所属先の利用状況を開く状態を用意する。"""
    actions = portal_module("actions.dashboard_projects")
    monkeypatch.setattr(actions, "route", lambda: "dashboard")
    monkeypatch.setitem(actions.ctx, "me", {**profile(), "projects": ["finance"]})


@pytest.mark.parametrize(
    ("errors", "slot", "heading", "value"),
    [
        pytest.param(
            True,
            "23:00:00",
            "エラーが最も多い時間帯",
            "エラー 2 件",
            id="errors",
            marks=pytest.mark.case_detail("最多エラーが同数なら後の時間帯を選ぶ。"),
        ),
        pytest.param(
            False,
            "23:00:00",
            "応答に最も時間がかかった時間帯",
            "最大応答時間 730 ms",
            id="latency",
            marks=pytest.mark.case_detail("エラーがないとき最長応答が同じなら後の時間帯を選ぶ。"),
        ),
    ],
)
def test_project_dashboard_summary_and_recommendation(
    portal_module: PortalModule,
    monkeypatch: pytest.MonkeyPatch,
    errors: bool,
    slot: str,
    heading: str,
    value: str,
) -> None:
    """UTC集計から調査先を示し、申請件数と同じ所属にある本人ログを別に表示する。"""
    project_page(portal_module, monkeypatch)
    actions = portal_module("actions.dashboard_projects")
    dashboard = portal_module("components.dashboard")
    points = [
        {
            "at": "2026-02-11T20:00:00Z",
            "calls": 100,
            "errors": 0,
            "denied": 0,
            "max_ms": 1800 if errors else 12,
        },
        {
            "at": "2026-02-11T22:00:00Z",
            "calls": 3,
            "errors": 2 if errors else 0,
            "denied": 0,
            "max_ms": 730,
        },
        {
            "at": "2026-02-11T23:00:00Z",
            "calls": 4,
            "errors": 2 if errors else 0,
            "denied": 1 if errors else 0,
            "max_ms": 730,
        },
        {"at": "2026-02-12T00:00:00Z", "calls": 0, "errors": 0, "denied": 0, "max_ms": 0},
    ]
    monkeypatch.setitem(
        actions.ctx,
        "dashboard_project",
        actions.ProjectDashboard(
            actions.viewer(),
            OPTIONS,
            "finance",
            PERIOD,
            {"points": points, "minutes": 60},
            [{"status": "approved"}, {"status": "pending"}, {"status": "cancelled"}],
            [
                {
                    "request_id": "own-23",
                    "operation": "/inventory",
                    "method": "GET",
                    "status": 200,
                    "at": points[2]["at"],
                }
            ],
            {"active_count": 2, "active_product_count": 1, "as_of": PERIOD[1]},
        ),
    )
    _, dom = render(dashboard.dashboard_view)
    content = visible_text(dom)
    assert "現在の絞り込み：会計" in content and heading in content
    peaks = [b for b in dom.getElementsByTagName("button") if b.getAttribute("data-peak") == "true"]
    assert [b.getAttribute("data-tooltip") for b in peaks] == ["23:00　4件"], (
        "[dashboard-graph-window] 件数の最大値でなく調査先の時間帯を強調する"
    )
    assert f"2026-02-11 {slot} UTC ～ 2026-02-12 00:00:00 UTC · {value}" in content
    cards = [el for el in dom.getElementsByTagName("article") if el.getAttribute("class") == "stat"]
    assert [visible_text(card) for card in cards] == [
        "直近24時間の呼び出し107",
        f"直近24時間のエラー{4 if errors else 0}",
        "承認待ち1",
        "有効なAPI・環境2",
        f"直近24時間の拒否（401・403・429）{1 if errors else 0}",
        "直近24時間の最大応答時間" + ("1,800 ms" if errors else "730 ms"),
        "承認済みの利用申請1",
        "利用できるAPI商品数（版・環境の重複を除く）1",
    ]
    assert "確認時刻：2026-02-12 00:15:00 UTC" in content
    assert "件数は現在の利用可否を示しません。" in content
    assert "この時間帯の本人ログを開く" in content
    assert [link.getAttribute("href") for link in dom.getElementsByTagName("a")] == ["#/logs/own-23"]
    assert "利用状況を再読み込み" not in content


@pytest.mark.parametrize(
    ("mode", "message"),
    [
        pytest.param(
            "unavailable",
            "メトリクスを取得できませんでした。",
            id="unavailable",
            marks=pytest.mark.case_detail("取得失敗をゼロ件と表示しない。"),
        ),
        pytest.param(
            "zero",
            "直近24時間に呼び出しはありません。",
            id="zero",
            marks=pytest.mark.case_detail("ゼロ件の時間帯を案内から外す。"),
        ),
        pytest.param(
            "no-points",
            "直近24時間に呼び出しはありません。",
            id="no-points",
            marks=pytest.mark.case_detail("空の履歴に棒の操作を出さない。"),
        ),
    ],
)
def test_project_dashboard_distinguishes_absence_from_failure(
    portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch, mode: str, message: str
) -> None:
    """取得に失敗した部分と正常に空の部分を区別し、別の情報は利用できる。"""
    project_page(portal_module, monkeypatch)
    actions = portal_module("actions.dashboard_projects")
    dashboard = portal_module("components.dashboard")
    point = {"at": "2026-02-11T23:00:00Z", "calls": 0, "errors": 0, "denied": 0, "max_ms": 0}
    unavailable = mode == "unavailable"
    metrics = None if unavailable else {"points": [point] if mode == "zero" else [], "minutes": 60}
    state = actions.ProjectDashboard(
        actions.viewer(),
        OPTIONS,
        "finance",
        PERIOD,
        metrics,
        [{"status": "pending"}] if unavailable else None,
        [] if unavailable else None,
        {"active_count": 0, "as_of": PERIOD[1]} if unavailable else None,
    )
    monkeypatch.setitem(actions.ctx, "dashboard_project", state)
    _, dom = render(dashboard.dashboard_view)
    content = visible_text(dom)
    assert message in content and "利用状況を再読み込み" in content
    assert "この時間帯の本人ログを開く" not in content
    assert ("直近24時間の呼び出し0" in content) is not unavailable
    assert ("直近24時間の最大応答時間—" in content) is not unavailable
    assert ("承認待ち1" in content) is unavailable
    assert ("直近24時間の呼び出しはありません。" in content) is unavailable
    assert ("最近の呼び出しを取得できませんでした。" in content) is not unavailable
    assert ("利用申請を取得できませんでした。" in content) is not unavailable
    assert ("有効なAPI・環境0" in content) is unavailable
    assert ("有効な利用権を取得できませんでした。" in content) is not unavailable
    bars = [b for b in dom.getElementsByTagName("button") if "time-bar" in b.getAttribute("class")]
    assert len(bars) == int(mode == "zero")


def test_project_dashboard_recovers_independent_sources(
    portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """所属の取得に失敗しても再試行でき、再表示は本人の同じUTC期間に限る。"""
    project_page(portal_module, monkeypatch)
    actions = portal_module("actions.dashboard_projects")
    dashboard = portal_module("components.dashboard")
    error = portal_module("apis.client").ResponseError("合成の一時障害", status=503)
    workspace = {
        "my_units": ["finance"],
        "units": [{"id": "finance", "name": "会計", "kind": "project", "parent": "", "stopped": False}],
    }
    affiliation = AsyncMock(side_effect=[error, {"my_units": [], "units": []}, workspace, workspace])
    metrics = AsyncMock(return_value={"points": [], "minutes": 60})
    requests = AsyncMock(
        side_effect=[
            error,
            [{"project": "finance", "status": "approved"}, {"project": "other", "status": "approved"}],
        ]
    )
    logs = AsyncMock(side_effect=[error, []])
    entitlements = AsyncMock(side_effect=[error, {"active_count": 0, "as_of": PERIOD[1]}])
    monkeypatch.setattr(actions.organization_api, "workspace", affiliation)
    monkeypatch.setattr(actions.activity_api, "metrics", metrics)
    monkeypatch.setattr(actions.access_api, "requests", requests)
    monkeypatch.setattr(actions.activity_api, "logs", logs)
    monkeypatch.setattr(actions.activity_api, "active_access_right_count", entitlements)
    monkeypatch.setattr(actions, "load", AsyncMock())
    subject = actions.viewer()

    async def exercise() -> None:
        await actions.select_dashboard_project()
        assert actions.ctx["dashboard_project_choice"] == (subject, "")
        assert await actions.load_project_dashboard("dashboard")
        assert "所属プロジェクトを取得できませんでした。" in visible_text(
            render(dashboard.dashboard_view)[1]
        )
        assert await actions.load_project_dashboard("dashboard")
        assert "現在選べる所属プロジェクトはありません。" in visible_text(
            render(dashboard.dashboard_view)[1]
        )
        metrics.assert_not_awaited()
        await actions.load_project_dashboard("dashboard")
        partial = actions.current_project_dashboard()
        assert partial.metrics == {"points": [], "minutes": 60}
        assert partial.requests is None and partial.logs is None and partial.entitlements is None
        await actions.load_project_dashboard("dashboard")
        recovered = actions.current_project_dashboard()
        assert recovered and recovered.options == OPTIONS and recovered.logs == []
        assert recovered.requests == [{"project": "finance", "status": "approved"}]
        assert recovered.entitlements == {"active_count": 0, "as_of": PERIOD[1]}
        assert [call.args for call in entitlements.await_args_list] == [("finance",), ("finance",)]
        start, end = recovered.period
        assert datetime.fromisoformat(end) - datetime.fromisoformat(start) == timedelta(hours=24)
        query = {"project": "finance", "start": start, "end": end}
        assert len(metrics.await_args_list) == 2
        assert metrics.await_args_list[-1].args == ({**query, "minutes": 60},)
        assert len(logs.await_args_list) == 2
        assert logs.await_args_list[-1].args == ({**query, "scope": "personal", "limit": 4},)
        await actions.close_project_dashboard()
        assert "dashboard_project_choice" not in actions.ctx
        assert actions.load.await_count == 2

    asyncio.run(exercise())
