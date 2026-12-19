"""部署とプロジェクトの画面で、集計対象と件数が同じ範囲であることを確かめる。"""

from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Page, Request, expect

from packages.tools.demo.seed_marketplace import CATALOG, offer
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, publish
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import navigate


def prepare_usage(api: httpx.Client) -> None:
    """通常の承認済み操作で、配下の二組織と別組織の成功・該当なしを記録する。"""
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    for key, kind, parent, name in (
        ("monitor-head", "department", "", "業務本部"),
        ("monitor-dept", "department", "monitor-head", "経理部"),
        ("finance", "project", "monitor-dept", "月次会計"),
        ("receiving", "project", "monitor-dept", "入荷照合"),
        ("outside", "project", "", "別組織の出荷"),
    ):
        api.put(
            "/api/workspace/units/" + key,
            headers=admin,
            json={"kind": kind, "parent": parent, "name": name},
        ).raise_for_status()
    for project in ("receiving", "outside"):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"unit_id": project, "subject": "consumer", "leader": False},
        ).raise_for_status()
    person = (
        api.post(
            "/api/members",
            headers=admin,
            json={
                "email": "monitor.qc@example.test",
                "full_name": "照合 花子",
                "project": "finance",
            },
        )
        .raise_for_status()
        .json()
    )
    for key, title, leader in (
        ("monitor-dept", "照合主任", True),
        ("finance", "月次担当", False),
    ):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"unit_id": key, "subject": person["subject"], "title": title, "leader": leader},
        ).raise_for_status()

    form = offer(next(row for row in CATALOG if row["slug"] == "warehouse-stock"))
    stock, _ = publish(api, owner, {**form, "targets": {"sandbox": "sample-sandbox"}})
    receiving, _ = publish(api, owner, {**FORM, "slug": "monitor-receiving", "name": "入荷集計API"})
    for resource, project in ((stock, "finance"), (receiving, "receiving"), (stock, "outside")):
        row = (
            api.post(
                resource + "/requests",
                headers=user,
                json={"project": project, "environment": "sandbox", "reason": "月次照合"},
            )
            .raise_for_status()
            .json()
        )
        accepted = (
            api.post(
                "/api/requests/" + row["id"],
                headers=owner,
                json={"action": "approve", "reason": "申請内容を確認", "revision": row["revision"]},
            )
            .raise_for_status()
            .json()
        )
        assert accepted["status"] == "approved"
    finance, receiving_user, outside = (
        invocation_headers(api, user, project=key) for key in ("finance", "receiving", "outside")
    )
    assert (
        api.get("/api/invoke/warehouse-stock/sandbox/finance/items", headers=finance).status_code == 200
    )
    missing = api.get("/api/invoke/warehouse-stock/sandbox/finance/items/NOT-FOUND", headers=finance)
    assert missing.status_code == 404 and missing.json() == {"message": "商品が見つかりません"}
    assert (
        api.get(
            "/api/invoke/monitor-receiving/sandbox/receiving/items", headers=receiving_user
        ).status_code
        == 200
    )
    assert (
        api.get("/api/invoke/warehouse-stock/sandbox/outside/items", headers=outside).status_code == 200
    )


def check_breakdown(page: Page, label: str, expected: dict[str, int]) -> None:
    """同じ画面の凡例とメーターで全内訳を照合する。"""
    section = page.locator(".usage-breakdowns section").filter(
        has=page.get_by_role("heading", name=label, exact=True)
    )
    expect(section.get_by_role("meter")).to_have_count(len(expected))
    for name, count in expected.items():
        gauge = section.get_by_role("meter", name=f"{name}の呼び出し件数", exact=True)
        expect(gauge).to_have_attribute("value", str(count))
        expect(gauge.locator("..").get_by_text(f"{count} 件", exact=True)).to_be_visible()


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で組織別の件数を照合する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で組織別の件数を照合する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で組織別の件数を照合する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で組織別の件数を照合する。"),
        ),
    ],
)
def test_workspace_monitor_uses_selected_unit(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """部署とその配下のプロジェクトを開き、階層・所属と独立した実績の内訳を照合する。"""
    api, page, capture = portal_session
    prepare_usage(api)
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    calls: list[tuple[str, str]] = []

    def observe(request: Request) -> None:
        path = urlsplit(request.url).path
        if path.startswith("/api/workspace/"):
            calls.append((request.method, path))

    page.on("request", observe)
    cases = (
        (
            "部署",
            "departments",
            "monitor-dept",
            "経理部",
            "業務本部",
            "照合主任",
            "リーダー",
            3,
            {"finance": 2, "receiving": 1},
            {"倉庫在庫": 2, "入荷集計API": 1},
        ),
        (
            "プロジェクト",
            "projects",
            "finance",
            "月次会計",
            "業務本部 / 経理部",
            "月次担当",
            "メンバー",
            2,
            {"finance": 2},
            {"倉庫在庫": 2},
        ),
    )
    for label, route, key, name, parent, title, role, total, project_rows, api_rows in cases:
        navigate(page, label)
        listing = page.get_by_role("table", name=f"{label}一覧")
        target = listing.get_by_role("link", name=name, exact=True)
        expect(
            target.locator("xpath=ancestor::tr").get_by_role("cell", name=parent, exact=True)
        ).to_be_visible()
        target.press("Enter")
        expect(page).to_have_url(str(api.base_url).rstrip("/") + f"/#/{route}/detail/{key}")
        expect(page.get_by_role("heading", name=f"{parent} / {name}", exact=True)).to_be_visible()
        member = (
            page.get_by_role("table", name="直接の所属メンバー")
            .get_by_role("row")
            .filter(has_text="照合 花子")
        )
        expect(member).to_contain_text(title)
        expect(member).to_contain_text(role)
        capture(page, f"{route}-scope-detail", "一覧から元の階層名と所属ごとの役職を確認")
        endpoint = f"/api/workspace/units/{key}/usage"
        with page.expect_response(lambda response: urlsplit(response.url).path == endpoint) as monitored:
            page.get_by_role("link", name="モニタリング", exact=True).press("Enter")
        assert monitored.value.ok
        observed = monitored.value.json()
        assert (observed["unit_id"], observed["calls"], observed["errors"]) == (key, total, 1)
        assert {row["project"]: row["calls"] for row in observed["by_project"]} == project_rows
        assert {row["name"]: row["calls"] for row in observed["by_api"]} == api_rows
        expect(page).to_have_url(str(api.base_url).rstrip("/") + f"/#/{route}/monitor/{key}")
        expect(page.get_by_role("heading", name=f"{label}のモニタリング", exact=True)).to_be_visible()
        stat = page.locator(".stat-grid")
        expect(stat.get_by_text("呼び出し", exact=True).locator("..").locator("strong")).to_have_text(
            f"{total} 件"
        )
        expect(
            stat.get_by_text("エラー", exact=True).locator("..").locator("strong"),
            "[workspace-monitor-error-count]",
        ).to_have_text("1 件")
        check_breakdown(page, "プロジェクト別の呼び出し", project_rows)
        check_breakdown(page, "API別の呼び出し", api_rows)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        capture(page, f"{route}-scope-monitor", "別の組織を含めず、総数・エラー・両方の内訳を表示")
    assert [path for method, path in calls if path.endswith("/usage")] == [
        "/api/workspace/units/monitor-dept/usage",
        "/api/workspace/units/finance/usage",
    ]
    assert all(method == "GET" for method, _ in calls)
