"""要件「利用状況を把握するとき、プロジェクト別の実績を確認できる」と画面仕様のUTC集計を検証する。"""

import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_guide import PortalModule, profile, visible_text

START = "2026-02-11T23:55:00Z"
END = "2026-02-12T00:10:00Z"
POINT = {"at": START, "calls": 13, "success": 10, "errors": 3, "denied": 1, "avg_ms": 17, "max_ms": 52}


@pytest.mark.parametrize(
    ("measure", "expected", "label"),
    [
        pytest.param(
            "calls",
            "13",
            "呼び出し件数",
            id="calls",
            marks=pytest.mark.case_detail("件数の表と棒に呼び出し総数を示す。"),
        ),
        pytest.param(
            "errors",
            "3",
            "エラー件数",
            id="errors",
            marks=pytest.mark.case_detail("エラーを選ぶと失敗した件数を示す。"),
        ),
        pytest.param(
            "denied",
            "1",
            "拒否件数",
            id="denied",
            marks=pytest.mark.case_detail("拒否を選ぶと拒否された件数を示す。"),
        ),
        pytest.param(
            "avg_ms",
            "17",
            "平均応答時間",
            id="average",
            marks=pytest.mark.case_detail("平均応答時間をミリ秒で示す。"),
        ),
    ],
)
def test_metrics_show_the_selected_measure_for_each_utc_bucket(
    portal_module: PortalModule,
    monkeypatch: pytest.MonkeyPatch,
    measure: str,
    expected: str,
    label: str,
) -> None:
    """利用状況の表と棒は、指定した表示指標とUTCの時間帯を示す。"""
    page = portal_module("components.metrics")
    ui = portal_module("runtime.portal_ui")
    monkeypatch.setitem(ui.ctx, "me", profile())
    monkeypatch.setitem(ui.ctx["filters"], "measure", measure)
    monkeypatch.setitem(
        ui.ctx, "metrics", {"start": START, "end": END, "minutes": 15, "points": [POINT]}
    )
    _, dom = render(page.metrics_view)
    table = dom.getElementsByTagName("table")[0]
    assert label in visible_text(table)
    assert expected in [visible_text(cell) for cell in table.getElementsByTagName("td")]
    assert "2026-02-11 23:55" in visible_text(table)
    assert "ログ" in visible_text(table)
    bars = [button.getAttribute("aria-label") for button in dom.getElementsByTagName("button")]
    assert any("23:55:00 UTC" in text and expected in text for text in bars)


def test_empty_period_identifies_the_absence_of_calls(
    portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """利用実績がない期間はUTCの範囲と空の結果を表示する。"""
    page = portal_module("components.metrics")
    ui = portal_module("runtime.portal_ui")
    monkeypatch.setitem(ui.ctx, "me", profile())
    monkeypatch.setitem(ui.ctx, "metrics", {"start": START, "end": END, "minutes": 15, "points": []})
    _, dom = render(page.metrics_view)
    content = visible_text(dom)
    assert "2026-02-11 23:55" in content and "2026-02-12 00:10" in content and "UTC" in content
    assert "記録はありません" in content
    assert "この時間帯のログを開く" not in content


@pytest.mark.parametrize(
    ("errors", "heading", "time", "error_count"),
    [
        pytest.param(
            3,
            "エラーが最も多い時間帯",
            "00:00:00",
            "6 件",
            id="errors",
            marks=pytest.mark.case_detail("エラー最多の同数の時間帯から直近を選ぶ。"),
        ),
        pytest.param(
            0,
            "応答に最も時間がかかった時間帯",
            "23:55:00",
            "0 件",
            id="latency",
            marks=pytest.mark.case_detail("エラーがないときは最も遅い応答を含む時間帯を選ぶ。"),
        ),
    ],
)
def test_metrics_investigation(
    portal_module: PortalModule, errors: int, heading: str, time: str, error_count: str
) -> None:
    """全期間の件数と最大値を示し、選択期間に収まる調査先を提示する。"""
    page = portal_module("components.metrics")
    points = [
        dict(POINT, at="2026-02-11T23:50:00Z", errors=errors, denied=int(bool(errors)), max_ms=94),
        dict(POINT, at="2026-02-12T00:00:00Z", errors=errors, denied=0, max_ms=20),
        dict(POINT, at="2026-02-12T00:10:00Z", calls=0, errors=0, denied=0, max_ms=0),
    ]
    data = {"start": START, "end": "2026-02-12T00:11:00Z", "minutes": 10, "points": points}
    _, dom = render(lambda: page.metrics_result(data, "calls"))
    assert [visible_text(el) for el in dom.getElementsByTagName("strong")] == [
        "26 件",
        error_count,
        f"{int(bool(errors))} 件",
        "94 ms",
    ]
    assert visible_text(dom.getElementsByTagName("h3")[0]) == heading
    line = next(visible_text(el) for el in dom.getElementsByTagName("p") if " · " in visible_text(el))
    assert line.split(" ～ ")[0].endswith(time + " UTC")


def test_drilldown_carries_only_the_selected_utc_interval(
    portal_module: PortalModule,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """日付をまたぐ棒を選ぶと、APIとプロジェクトの条件を保ってその区間のログへ移る。"""
    chart = portal_module("components.activity_filters")
    ui = portal_module("runtime.portal_ui")
    monkeypatch.setitem(ui.ctx, "me", profile())
    filters = dict(ui.ctx["filters"], project="fulfillment", asset="stock", minutes="15")
    monkeypatch.setitem(ui.ctx, "filters", filters)
    navigate = AsyncMock()
    monkeypatch.setattr(chart, "go", navigate)
    monkeypatch.setitem(ui.ctx, "access_id", "old-id")
    asyncio.run(chart.inspect_bucket(START, 60, ("2026-02-11T23:58:00Z", END)))
    selected = ui.ctx["filters"]
    start = datetime.fromisoformat(selected["start"])
    end = datetime.fromisoformat(selected["end"])
    assert start.replace(tzinfo=None) == datetime(2026, 2, 11, 23, 58)
    assert end - start == timedelta(minutes=12)
    assert ui.ctx["access_id"] == ""
    assert selected["project"] == "fulfillment" and selected["asset"] == "stock"
    navigate.assert_awaited_once_with("logs")


@pytest.mark.parametrize(
    "explicit",
    [
        pytest.param(
            True,
            id="absolute",
            marks=pytest.mark.case_detail("開始・終了を指定したらその区間を集計する。"),
        ),
        pytest.param(
            False,
            id="relative",
            marks=pytest.mark.case_detail("相対期間を選んだら指定時間数のUTC区間を集計する。"),
        ),
    ],
)
def test_selected_metric_filters_reach_the_api(
    portal_module: PortalModule,
    monkeypatch: pytest.MonkeyPatch,
    explicit: bool,
) -> None:
    """API・環境・プロジェクトと応答コードを選ぶと、指定の条件・期間・間隔で集計を取得する。"""
    data = portal_module("pages.organization.metrics")
    controls = portal_module("components.activity_filters")
    activity = portal_module("apis.activity")
    ui = portal_module("runtime.portal_ui")
    monkeypatch.setitem(ui.ctx, "me", profile())
    fields = {
        "f-asset": "inventory",
        "f-project": "warehouse",
        "f-env": "production",
        "f-status": "503",
        "f-minutes": "15",
        "f-hours": "custom" if explicit else "24",
        "f-unit": "",
        "f-measure": "errors",
        "f-start-date": START[:10],
        "f-start-time": START[11:16],
        "f-end-date": END[:10],
        "f-end-time": END[11:16],
    }
    monkeypatch.setattr(controls, "value", fields.__getitem__)
    monkeypatch.setattr(controls, "load", AsyncMock())
    monkeypatch.setattr(data, "load_dimensions", AsyncMock())
    summary = {"start": START, "end": END, "minutes": 15, "points": [POINT]}
    metrics = AsyncMock(return_value=summary)
    monkeypatch.setattr(activity, "metrics", metrics)
    asyncio.run(controls.apply_filters(True))
    asyncio.run(data.load_metrics("metrics"))
    metrics.assert_awaited_once()
    assert metrics.await_args is not None
    params = metrics.await_args.args[0]
    assert {key: params[key] for key in ("asset_id", "project", "environment", "status", "minutes")} == {
        "asset_id": "inventory",
        "project": "warehouse",
        "environment": "production",
        "status": "503",
        "minutes": "15",
    }
    if explicit:
        assert params["start"] == START and params["end"] == END
    else:
        start, end = (datetime.fromisoformat(params[k]) for k in ("start", "end"))
        assert start.utcoffset() == end.utcoffset() == timedelta(0)
        assert end - start == timedelta(hours=24)
    assert ui.ctx["metrics"] == summary


def test_catalog_interest_filters_and_history(
    portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """集計条件の変更と商品選択で期間・ページを保持し、氏名・所属・検索時の質問を表示する。"""
    screen = portal_module("pages.organization.catalog_interest")
    component = portal_module("components.catalog_interest")
    client = portal_module("apis.client")
    assert screen.SCREENS[0].visible({"allowed_screens": ["catalog-interest"]}) and not screen.SCREENS[
        0
    ].visible({})
    monkeypatch.delitem(component.ctx, "interest_report", raising=False)
    render(component.interest_view)
    report = {
        "scope": "supply",
        "scopes": {"supply": "提供チーム"},
        "registered": 3,
        "active": 2,
        "products": [],
        "more_products": False,
        "more_history": False,
        "history": [],
    }
    getter = AsyncMock(return_value=report)
    monkeypatch.setattr(client, "request_object", getter)
    asyncio.run(component.load_interest("catalog-interest"))
    assert "この期間の閲覧・検索記録はありません" in visible_text(render(component.interest_view)[1])
    monkeypatch.setattr(
        component, "value", {"interest-scope": "supply", "interest-days": "7"}.__getitem__
    )
    asyncio.run(component.apply_filters())
    assert "scope=supply&days=7" in str(getter.await_args)
    report.update(
        products=[{"id": "one", "name": "商品A", "views": 3, "visitors": 2, "searches": 1}],
        more_products=True,
        more_history=True,
        history=[
            {
                "at": START,
                "subject": "reader",
                "name": "閲覧者",
                "projects": ["finance"],
                "kind": "search",
                "question": "棚卸の方法",
            },
            {
                "at": END,
                "subject": "visitor",
                "name": "訪問者",
                "projects": [],
                "kind": "view",
                "question": "",
            },
        ],
    )
    asyncio.run(component.refresh("supply", "7", 25, "one", "商品A", 25))
    doc = visible_text(render(component.interest_view)[1])
    for label in (
        "登録ユーザー 3 人",
        "アクティブユーザー 2 人",
        "finance",
        "棚卸の方法",
        "所属なし",
        "詳細閲覧",
        "前の商品",
        "次の履歴",
    ):
        assert label in doc


def test_zero_error_window_is_not_idle(portal_module: PortalModule) -> None:
    """同じ期間で呼び出しがない枠とエラーが0件の枠を棒の表示・読み上げ・表で区別する。"""
    page = portal_module("components.metrics")
    idle = dict(POINT, calls=0, errors=0, success=0, denied=0, avg_ms=0, max_ms=0)
    active = dict(POINT, at="2026-02-12T00:00:00Z", success=13, errors=0, denied=0)
    data = {"start": START, "end": END, "minutes": 5, "points": [idle, active]}
    _, dom = render(lambda: page.metrics_result(data, "errors"))
    bars = [b for b in dom.getElementsByTagName("button") if b.getAttribute("class") == "time-bar"]
    assert [visible_text(b) for b in bars] == ["—", "0"], "[metrics-idle-mark]"
    assert bars[0].getAttribute("aria-label").endswith("呼び出しなし")
    assert bars[1].getAttribute("aria-label").endswith("エラー件数 0")
    for bar in bars:
        assert bar.getAttribute("title") == bar.getAttribute("aria-label")
    rows = dom.getElementsByTagName("tbody")[0].getElementsByTagName("tr")
    values = [visible_text(row.getElementsByTagName("td")[1]) for row in rows]
    assert values == ["呼び出しなし", "0"], "[metrics-idle-cell]"
