"""一覧の再読み込みは商品詳細から一覧に戻る時だけ行う。"""

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate, open_product_page
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "outcome"),
    [
        pytest.param(
            390,
            "leave",
            id="mobile-leave",
            marks=pytest.mark.case_detail("スマートフォン幅で詳細から戻った時に一覧を読み直す"),
        ),
        pytest.param(
            1440,
            "leave",
            id="desktop-leave",
            marks=pytest.mark.case_detail("通常幅で詳細から戻った時に一覧を読み直す"),
        ),
        pytest.param(
            1440,
            "show",
            id="desktop-show",
            marks=pytest.mark.case_detail("通常幅で変更履歴への移動時にも一覧を再取得しない"),
        ),
        pytest.param(
            1440,
            "expire",
            id="desktop-expire",
            marks=pytest.mark.case_detail("通常幅で一覧へ復帰する時の認証期限切れを知らせる"),
        ),
    ],
)
def test_catalog_detail_does_not_wait_for_results(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, outcome: str
) -> None:
    """商品や変更履歴を開く時は再検索せず、一覧に戻った時の読み込みと認証切れを区別する。"""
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
    reads: list[str] = []
    page.on("request", lambda req: reads.append(req.url) if "/api/catalog-page?" in req.url else None)
    chosen.press("Enter")
    expect(page.get_by_role("heading", name=title, level=1, exact=True)).to_be_visible()
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/api/" + asset["id"])
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    expect(back).to_have_attribute("href", "#" + listing_url.partition("#")[2])
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(page.get_by_role("navigation", name="検索結果", exact=True)).to_have_count(0)
    assert not reads, "[catalog-detail-no-search] 商品を開いたときは検索しない"
    proof = f"catalog-detail-delay/{request.node.callspec.id}"
    capture_image(request.node, proof, page, "detail-before-results", "再検索せずに開いた商品詳細")
    if outcome == "show":
        open_product_page(page, "変更履歴")
        expect(page.get_by_role("region", name="公開版の変更履歴", exact=True)).to_be_visible()
        expect(back).to_have_attribute("href", "#" + listing_url.partition("#")[2])
        assert not reads, "[catalog-tabs-no-search] 変更履歴を開いたときも検索しない"
        outcome_caption = "変更履歴も全幅で表示"
    else:
        outstanding: list[Route] = []
        page.route("**/api/catalog-page?*", lambda route: outstanding.append(route), times=1)
        with page.expect_request("**/api/catalog-page?*"):
            back.press("Enter")
        expect(page).to_have_url(listing_url)
        assert len(outstanding) == len(reads) == 1
        if outcome == "leave":
            outstanding[0].continue_()
            expect(chosen).to_be_focused()
            expect(search).to_have_value("倉庫在庫")
            expect(page.get_by_role("heading", level=1, name="APIカタログ")).to_be_visible()
            outcome_caption = "元の検索条件と選択位置に復帰"
        else:
            outstanding[0].fulfill(status=401, json={"detail": "セッションの有効期限が切れました。"})
            expect(page.get_by_role("button", name="利用チーム", exact=True)).to_be_visible()
            expect(page.get_by_role("heading", name=title, level=1, exact=True)).to_have_count(0)
            outcome_caption = "認証期限切れの後に再ログインを案内"
    capture_image(request.node, proof, page, "detail-outcome", outcome_caption)
