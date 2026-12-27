"""補助の検索応答を保留しても、商品詳細を読み操作できることを確かめる。"""

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "outcome"),
    [
        pytest.param(
            390,
            "leave",
            id="mobile-leave",
            marks=pytest.mark.case_detail("スマートフォン幅で応答を待たず一覧に戻る"),
        ),
        pytest.param(
            1440,
            "leave",
            id="desktop-leave",
            marks=pytest.mark.case_detail("通常幅で応答を待たず一覧に戻る"),
        ),
        pytest.param(
            1440,
            "show",
            id="desktop-show",
            marks=pytest.mark.case_detail("通常幅で補助一覧が後から表示されても操作対象を保つ"),
        ),
        pytest.param(
            1440,
            "expire",
            id="desktop-expire",
            marks=pytest.mark.case_detail("通常幅で遅れて認証期限切れが返ると再ログインを示す"),
        ),
    ],
)
def test_catalog_detail_does_not_wait_for_results(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, outcome: str
) -> None:
    """補助一覧より先に詳細を操作でき、遅い応答を別画面へ表示しない。"""
    api, page, _ = portal_session
    provider = headers(api, "provider")
    title, alternative = "倉庫在庫 照会", "倉庫在庫 集計"
    _, asset = publish(api, provider, {**FORM, "name": title})
    publish(api, provider, {**FORM, "name": alternative, "slug": "stock-total"})
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    search = page.get_by_label("キーワードで検索")
    search.fill("倉庫在庫")
    with page.expect_response("**/api/catalog-page?*") as filtered:
        search.press("Enter")
    assert filtered.value.ok
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    listing = page.get_by_role("table", name="API一覧")
    expect(listing.get_by_role("link", name=alternative, exact=True)).to_be_visible()
    chosen = listing.get_by_role("link", name=title, exact=True)
    expect(chosen).to_be_visible()
    listing_url = page.url
    assert "q=" in listing_url
    chosen.focus()
    outstanding: list[Route] = []
    page.route("**/api/catalog-page?*", lambda route: outstanding.append(route), times=1)
    with page.expect_request("**/api/catalog-page?*"):
        chosen.press("Enter")
    expect(
        page.get_by_role("heading", name=title, level=1, exact=True),
        "[catalog-detail-before-results] 一覧の応答を待たず商品を表示する",
    ).to_be_visible(timeout=5000)
    assert len(outstanding) == 1
    held = outstanding[0]
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/api/" + asset["id"])
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    expect(back).to_have_attribute("href", "#" + listing_url.partition("#")[2])
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    panel = page.get_by_role("navigation", name="検索結果", exact=True)
    expect(panel).to_have_count(0)
    proof = f"catalog-detail-delay/{request.node.callspec.id}"
    capture_image(request.node, proof, page, "detail-before-results", "補助一覧を待たずに開いた詳細")
    if outcome == "leave":
        back.press("Enter")
        expect(page).to_have_url(listing_url)
        expect(chosen).to_be_focused()
        with page.expect_request_finished(lambda req: req == held.request) as received:
            held.continue_()
        response = received.value.response()
        assert response is not None and response.ok
        expect(page.get_by_role("heading", level=1, name="APIカタログ")).to_be_visible()
        expect(search).to_have_value("倉庫在庫")
        expect(panel).to_have_count(0)
        outcome_caption = "遅い応答を表示せず元の一覧に復帰"
    elif outcome == "show":
        operations = page.locator("#api-operations")
        before = operations.bounding_box()
        assert before
        back.focus()
        held.continue_()
        expect(panel.get_by_role("link", name=alternative, exact=True)).to_be_visible()
        expect(back).to_be_focused()
        assert operations.bounding_box() == before, "[catalog-results-space-reserved]"
        outcome_caption = "詳細を動かさずに後から届いた検索結果を横に表示"
    else:
        held.fulfill(status=401, json={"detail": "セッションの有効期限が切れました。"})
        expect(page.get_by_role("button", name="利用チーム", exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name=title, level=1, exact=True)).to_have_count(0)
        outcome_caption = "認証期限切れの後に再ログインを案内"
    capture_image(request.node, proof, page, "detail-outcome", outcome_caption)
