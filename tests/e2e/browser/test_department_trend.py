"""担当部署の構成とUTC実績を、同じ画面・同じ範囲で確認する。"""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.e2e.browser.test_workspace_monitor_scope import prepare_usage
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で担当階層とUTC実績を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で担当階層とUTC実績を確認する。"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("標準幅の明色で担当階層とUTC実績を確認する。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("標準幅の暗色で担当階層とUTC実績を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で担当階層とUTC実績を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅の暗色で担当階層とUTC実績を確認する。"),
        ),
    ),
)
def test_department_leader_scope_and_utc_trend(
    portal_session: PortalSession, request: pytest.FixtureRequest, tmp_path: Path, width: int, theme: str
) -> None:
    """部署リーダーが担当と配下の直接所属・UTC実績を照合し、既存の対応タスクを開く。"""
    api, page, _ = portal_session
    email = prepare_usage(api, include_child_department=True)
    # 同じUTC時間に独立した範囲外の記録を置き、範囲を外すと最多件数も変わるようにする。
    current_hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    finance_hour, receiving_hour = current_hour - timedelta(hours=2), current_hour - timedelta(hours=3)
    with closing(sqlite3.connect(tmp_path / "portal.db")) as database, database:
        for project, at, count in (
            ("finance", finance_hour, 2),
            ("receiving", receiving_hour, 1),
            ("outside", finance_hour, 1),
        ):
            stamp = (at + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S.%f")
            cursor = database.execute(
                "UPDATE invocation_logs SET at = ? WHERE project = ?", (stamp, project)
            )
            assert cursor.rowcount == count
    admin = headers(api, "admin")
    workspace = api.get("/api/workspace", headers=admin).raise_for_status().json()
    leader = next(
        row
        for row in workspace["memberships"]
        if row["unit_id"] == "monitor-dept" and row["full_name"] == "照合 花子"
    )
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={
            "subject": leader["subject"],
            "unit_id": "finance",
            "title": "月次担当",
            "leader": True,
        },
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(str(api.base_url))
    page.get_by_text("追加したユーザーでログイン", exact=True).click()
    page.get_by_label("登録メールアドレス").fill(email)
    with page.expect_response(
        lambda response: urlsplit(response.url).path == "/api/me" and response.ok,
    ) as signed_in:
        page.get_by_role("button", name="このユーザーでログイン", exact=True).click()
    me = signed_in.value.json()
    assert me["subject"] == leader["subject"] and not me["admin"] and not me["auditor"]
    assert set(me["leads"]) == {"monitor-dept", "finance"}
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    observed: list[tuple[str, str, dict[str, list[str]]]] = []

    def observe(outgoing: Request) -> None:
        url = urlsplit(outgoing.url)
        if url.path.startswith("/api/"):
            observed.append((outgoing.method, url.path, parse_qs(url.query)))

    page.on("request", observe)

    for key, name, calls, errors in (
        ("monitor-dept", "経理部", 3, 1),
        ("monitor-child", "入荷照合グループ", 1, 0),
    ):
        navigate(page, "部署")
        page.get_by_role("table", name="部署一覧").get_by_role("link", name=name, exact=True).click()
        with page.expect_response(
            lambda response: urlsplit(response.url).path == "/api/metrics",
        ) as interval:
            page.get_by_role("link", name="モニタリング", exact=True).press("Enter")
        assert interval.value.ok
        query = parse_qs(urlsplit(interval.value.url).query)
        assert query["unit"] == [key] and query["minutes"] == ["60"]
        assert set(query) == {"unit", "minutes", "start", "end"}
        points = interval.value.json()["points"]
        assert len(points) == 24 and sum(point["calls"] for point in points) == calls
        assert sum(point["errors"] for point in points) == errors
        expected = (
            [(receiving_hour, 1, 0), (finance_hour, 2, 1)]
            if key == "monitor-dept"
            else [(receiving_hour, 1, 0)]
        )
        assert [
            (datetime.fromisoformat(point["at"]), point["calls"], point["errors"])
            for point in points
            if point["calls"]
        ] == expected
        scope = page.get_by_role("region", name="担当範囲", exact=True)
        chart = page.get_by_role("region", name="呼び出しの推移（UTC）", exact=True)
        expect(scope.locator(f'[data-unit="{key}"]')).to_contain_text(name)
        expect(scope.locator('[data-unit="monitor-child"]')).to_contain_text("直接所属：1 人")
        expect(scope.get_by_text("別組織の出荷", exact=True)).to_have_count(0)
        peak = max(points, key=lambda point: point["calls"])
        peak_at = peak["at"][:16].replace("T", " ")
        expect(
            chart.get_by_text(f"最多：{peak_at} UTC · {peak['calls']} 件", exact=True)
        ).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        if key == "monitor-dept":
            expect(scope.locator('[data-unit="monitor-dept"]')).to_contain_text("直接所属：1 人")
            expect(scope.locator('[data-unit="monitor-dept"]')).to_contain_text("部署リーダー（本人）")
            expect(scope.locator('[data-unit="finance"]')).to_contain_text(
                "プロジェクトリーダー（本人）"
            )
            capture_scene(
                request.node, page, 449, 0, "leader", page.locator(".department-scope-monitor")
            )
            capture_image(
                request.node,
                request.node.name,
                page,
                "department-scoped-utc-trend",
                "選択した担当部署の直接所属・配下を含むUTC実績",
            )
        else:
            expect(scope.locator('[data-unit="monitor-dept"], [data-unit="finance"]')).to_have_count(0)
        chart.get_by_text("時間帯別の内訳", exact=True).press("Enter")
        table = chart.get_by_role("table", name="時間帯別の利用実績（UTC）")
        expect(table.get_by_role("row")).to_have_count(25)
        actual = table.get_by_role("row").evaluate_all(
            "(rows) => rows.slice(1).map(row => Array.from(row.cells).map(c => c.textContent.trim()))"
        )
        assert actual == [
            [point["at"][5:16].replace("T", " "), str(point["calls"]), str(point["errors"])]
            for point in points
        ], "[department-utc-call-count]"
    expect(scope.get_by_role("link", name="承認依頼を見る")).to_have_attribute(
        "href", "#/tasks?scope=actionable"
    )
    scope.get_by_role("link", name="承認依頼を見る").press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/tasks?scope=actionable")
    expect(page.get_by_label("審査タスクの表示")).to_have_value("actionable")
    assert [query["unit"] for _, path, query in observed if path == "/api/metrics"] == [
        ["monitor-dept"],
        ["monitor-child"],
    ]
    assert all(method == "GET" for method, path, _ in observed if path != "/api/client-events")
