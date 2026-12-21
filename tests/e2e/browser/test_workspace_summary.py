"""管理者が一覧の対象と人数を取り違えず、一般の一覧には集計を渡さない。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Response, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]

VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("390pxの明色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("390pxの暗色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("1440pxの明色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("1440pxの暗色で選択した組織の表示と操作を確認する。"),
    ),
)


def is_summary(response: Response) -> bool:
    return urlsplit(response.url).path == "/api/workspace/unit-summaries"


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_workspace_summary_pages(portal_session: PortalSession, width: int, theme: str) -> None:
    """対象は表示中の一ページだけで、子・別組織の所属や旧ページの応答を集計しない。"""
    api, page, capture = portal_session
    admin, member = (headers(api, name) for name in ("admin", "consumer"))
    profile = api.get("/api/me/profile", headers=member).raise_for_status().json()
    api.patch(
        "/api/me/profile",
        headers=member,
        json={
            "revision": profile["revision"],
            "full_name": "組織試験の名前",
            "display_name": "合成リーダー",
        },
    ).raise_for_status()
    for kind, label in (("department", "部署"), ("project", "プロジェクト")):
        for n in range(12):
            api.put(
                f"/api/workspace/units/summary-{kind}-{n:02d}",
                headers=admin,
                json={
                    "kind": kind,
                    "name": f"集計試験{label}{n:02d}",
                    "parent": "summary-department-00" if kind == "department" and n == 1 else "",
                    **({"interest_access": "off"} if kind == "project" else {}),
                },
            ).raise_for_status()
        for subject in ("consumer", "provider"):
            api.put(
                "/api/workspace/memberships",
                headers=admin,
                json={
                    "subject": subject,
                    "unit_id": f"summary-{kind}-00",
                    "leader": subject == "consumer",
                },
            ).raise_for_status()
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": "provider", "unit_id": f"summary-{kind}-11"},
        ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 950})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    for kind, label in (("department", "部署"), ("project", "プロジェクト")):
        table = page.get_by_role("table", name=f"{label}一覧")
        with page.expect_response(is_summary) as first:
            navigate(page, label)
        assert first.value.ok
        keys = parse_qs(urlsplit(first.value.url).query)["keys"]
        assert len(keys) == len(set(keys)) == 10 and f"summary-{kind}-11" not in keys
        target = table.get_by_role("row").filter(
            has=page.get_by_role("link", name=f"集計試験{label}00", exact=True)
        )
        expect(target.get_by_role("cell", name="2人", exact=True)).to_be_visible()
        expect(target.get_by_role("cell", name="合成リーダー", exact=True)).to_be_visible()
        with page.expect_response(is_summary) as second:
            page.get_by_role("link", name="次へ", exact=True).click()
        assert second.value.ok
        second_keys = parse_qs(urlsplit(second.value.url).query)["keys"]
        assert 1 <= len(second_keys) <= 10 and not set(second_keys) & set(keys)
        last = table.get_by_role("row").filter(
            has=page.get_by_role("link", name=f"集計試験{label}11", exact=True)
        )
        expect(last.get_by_role("cell", name="1人", exact=True)).to_be_visible()
        expect(last.get_by_role("cell", name="なし", exact=True)).to_be_visible()
        expect(table.get_by_text("合成リーダー")).to_have_count(0)
        capture(page, f"workspace-summary-{kind}", "表示ページだけの実際の所属とリーダー")
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")

    browser = page.context.browser
    assert browser
    viewer = browser.new_page(viewport={"width": width, "height": 950})
    try:
        reads: list[str] = []
        viewer.on(
            "request",
            lambda req: (
                reads.append(req.url)
                if urlsplit(req.url).path == "/api/workspace/unit-summaries"
                else None
            ),
        )
        open_portal(api, viewer, "利用チーム")
        navigate(viewer, "プロジェクト")
        table = viewer.get_by_role("table", name="プロジェクト一覧")
        expect(table.get_by_role("columnheader", name="人数", exact=True)).to_have_count(0)
        expect(table.get_by_role("columnheader", name="リーダー", exact=True)).to_have_count(0)
        assert reads == []
    finally:
        viewer.close()
