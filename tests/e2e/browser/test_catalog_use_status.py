"""公開カタログで現在の申請・利用状態を読み分け、取得失敗と混同しない。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]

ACTIVE = "現在の利用を照合する在庫"
OTHER = "申請していない在庫"
NEUTRAL = "申請なし"


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭い暗色の比較表で商品名の下に表示する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="desktop-light",
            marks=pytest.mark.case_detail("広い明色の一覧で行ごとの状態を区別する。"),
        ),
    ],
)
def test_catalog_distinguishes_current_use(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """承認待ち・利用中・該当なしを見分け、取得失敗では直前の状態を表示しない。"""
    api, page, _ = portal_session
    provider, consumer = (headers(api, role) for role in ("provider", "consumer"))
    path, _ = publish(api, provider, {**FORM, "name": ACTIVE})
    publish(api, provider, {**FORM, "name": OTHER, "slug": "comparison-other"})
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("combobox", name="表示モード").select_option(mode)
    navigate(page, "APIカタログ")

    def read_after_reload() -> int:
        """カタログの応答を待ち、PyScriptの初期化と業務結果を分けて確認する。"""
        with page.expect_response("**/api/catalog-page?*") as loaded:
            page.reload()
        return loaded.value.status

    table = page.get_by_role("table", name="API一覧")
    row = table.get_by_role("row").filter(has=page.get_by_role("link", name=ACTIVE, exact=True))
    other = table.get_by_role("row").filter(has=page.get_by_role("link", name=OTHER, exact=True))
    expect(
        row.locator(".catalog-state:visible, .pinned-status:visible").get_by_text(NEUTRAL, exact=True),
        "[catalog-current-use-none]",
    ).to_be_visible()
    expect(
        other.locator(".catalog-state:visible, .pinned-status:visible").get_by_text(NEUTRAL, exact=True)
    ).to_be_visible()
    capture_image(
        request.node, f"catalog-use/{mode}", page, "catalog-use-none", "申請と利用がない二商品"
    )
    pending = (
        api.post(
            path + "/requests",
            headers=consumer,
            json={"project": "finance", "environment": "sandbox", "reason": "棚卸しに必要"},
        )
        .raise_for_status()
        .json()
    )
    assert pending["status"] == "pending"
    assert read_after_reload() == 200
    expect(
        row.locator(".catalog-state:visible, .pinned-status:visible").get_by_text("承認待ち", exact=True)
    ).to_be_visible()
    expect(
        row.locator(".catalog-state:visible, .pinned-status:visible").get_by_text(NEUTRAL, exact=True)
    ).to_have_count(0)
    expect(
        other.locator(".catalog-state:visible, .pinned-status:visible").get_by_text(NEUTRAL, exact=True)
    ).to_be_visible()

    decision = api.post(
        "/api/requests/" + pending["id"],
        headers=provider,
        json={"action": "approve", "revision": pending["revision"], "reason": "利用条件を確認"},
    ).raise_for_status()
    assert decision.json()["status"] == "approved"
    assert read_after_reload() == 200
    expect(
        row.locator(".catalog-state:visible, .pinned-status:visible").get_by_text("利用中", exact=True)
    ).to_be_visible()
    expect(
        row.locator(".catalog-state:visible, .pinned-status:visible").get_by_text("承認待ち", exact=True)
    ).to_have_count(0)
    expect(
        other.locator(".catalog-state:visible, .pinned-status:visible").get_by_text(NEUTRAL, exact=True)
    ).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture_image(
        request.node, f"catalog-use/{mode}", page, "catalog-use-mixed", "利用中と申請なしを区別"
    )

    page.route(
        "**/api/catalog-page?*", lambda route: route.fulfill(status=503, json={"detail": "検証用"})
    )
    assert read_after_reload() == 503
    expect(page.get_by_role("alert").get_by_text("APIカタログを読み込めませんでした")).to_be_visible()
    expect(table).to_have_count(0)
    expect(page.get_by_text(NEUTRAL, exact=True)).to_have_count(0)
