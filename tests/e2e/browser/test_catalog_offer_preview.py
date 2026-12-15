"""商品を選んでから申請に進む前に、公開された環境の利用条件を比較する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("幅390pxの暗色で使用条件を比較。"),
        ),
        pytest.param(
            1440,
            "light",
            id="desktop-light",
            marks=pytest.mark.case_detail("通常幅の明色で使用条件を比較。"),
        ),
    ],
)
def test_catalog_offer_preview_keeps_comparison(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """実商品を絞り込み、環境ごとの条件を読み、未同意のまま申請欄に進める。"""
    api, page, _ = portal_session
    owner = headers(api, "provider")
    sandbox_terms = "検証では合成したSKUだけを使用してください。"
    production_terms = "本番では明細を外部に持ち出さないでください。"
    private_answer = "合成の承認コード候補"
    title = "倉庫在庫照会"
    _, item = publish(
        api,
        owner,
        {
            **FORM,
            "name": title,
            "offers": {
                "sandbox": {"route": "provider", "terms": sandbox_terms},
                "production": {
                    "route": "custom",
                    "steps": ["admin", "provider"],
                    "instructions": "利用目的と対象部門を記入します。",
                    "terms": production_terms,
                    "fields": [
                        {"label": "申請対象部門", "required": True, "allowed_values": [private_answer]}
                    ],
                },
            },
        },
    )
    _, other = publish(api, owner, {**FORM, "name": "倉庫在庫集計", "slug": "stock-total"})
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("combobox", name="表示モード").select_option(theme)
    navigate(page, "APIカタログ")
    query = page.get_by_label("キーワードで検索")
    query.fill("倉庫在庫")
    with page.expect_response("**/api/catalog-page?*"):
        query.press("Enter")
    heading = page.get_by_role("heading", name=title, level=1, exact=True)
    table = page.get_by_role("table", name="API一覧")
    selected = table.get_by_role("link", name=title, exact=True)
    href = selected.get_attribute("href")
    assert href == f"#/api/{item['id']}"
    selected.focus()
    selected.press("Enter")
    expect(heading).to_be_visible()
    current = page.url
    comparison = page.get_by_role("navigation", name="検索結果", exact=True)
    if width == 1440:
        expect(comparison.get_by_role("link", name=other["name"], exact=True)).to_be_visible()
    else:
        expect(comparison).to_be_hidden()

    conditions = page.locator(".usage-conditions")
    toggle = conditions.locator("summary")
    expect(toggle, "[catalog-offer-preview] 詳細画面で利用条件を先に読める").to_be_visible()
    expect(conditions).not_to_have_attribute("open", "")
    expect(page.get_by_text(production_terms, exact=True)).to_be_hidden()
    toggle.press("Enter")
    expect(toggle).to_be_focused()
    gap = conditions.evaluate(
        """element => element.querySelector('section').getBoundingClientRect().top
          - element.querySelector('summary').getBoundingClientRect().bottom"""
    )
    assert gap >= 12, f"[catalog-offer-focus-clearance] 環境の見出しとフォーカス枠の間隔が不足: {gap}px"
    blocks = conditions.get_by_role("region")
    expect(blocks).to_have_count(2)
    sandbox = conditions.get_by_role("region", name="基本版（検証）", exact=True)
    production = conditions.get_by_role("region", name="本番", exact=True)
    expect(sandbox.get_by_text(sandbox_terms, exact=True)).to_be_visible()
    expect(production.get_by_text(production_terms, exact=True)).to_be_visible()
    expect(production.get_by_text("承認フロー　指定された順番で審査", exact=True)).to_be_visible()
    expect(production.get_by_text("申請対象部門（必須）", exact=True)).to_be_visible()
    expect(production.get_by_text("利用目的と対象部門を記入します。", exact=True)).to_be_visible()
    expect(conditions.get_by_text(private_answer, exact=True)).to_have_count(0)
    expect(conditions.get_by_role("checkbox")).to_have_count(0)
    expect(conditions.get_by_role("region", name="準本番", exact=True)).to_have_count(0)
    expect(conditions.get_by_role("region", name="本番", exact=True)).not_to_contain_text(sandbox_terms)
    expect(page).to_have_url(current)
    expect(page.get_by_role("heading", name="API操作一覧")).to_be_visible()
    expect(page.get_by_text("公開版の変更履歴", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture_image(
        request.node, f"catalog-offer/{theme}", page, "catalog-offer-preview", "利用条件の事前確認"
    )

    toggle.press("Space")
    expect(conditions).not_to_have_attribute("open", "")
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    back.press("Enter")
    expect(query).to_have_value("倉庫在庫")
    expect(selected).to_be_focused()
    selected.press("Enter")
    expect(heading).to_be_visible()
    page.get_by_role("link", name="利用申請へ進む", exact=True).press("Enter")
    expect(page.get_by_role("heading", name="利用申請", level=1, exact=True)).to_be_visible()
    base = str(api.base_url).rstrip("/")
    expect(page).to_have_url(f"{base}/#/apply/{item['id']}")
    page.locator("#environment").select_option("production")
    expect(page.get_by_text(production_terms, exact=True)).to_be_visible()
    approval = page.get_by_label("本番の利用規約に同意する")
    expect(approval).not_to_be_checked()
    capture_image(
        request.node, f"catalog-offer/{theme}", page, "catalog-offer-consent", "申請画面で同意が必要"
    )

    # 一覧の選択履歴を共有しない新規コンテキストでも、同じ公開商品を表示する。
    browser = page.context.browser
    assert browser is not None
    direct = browser.new_page(viewport={"width": width, "height": 844})
    detail_url = f"{base}/{href}"
    try:
        direct.goto(detail_url)
        direct.get_by_role("button", name="利用チーム", exact=True).click()
        expect(direct).to_have_url(detail_url)
        expect(direct.get_by_role("heading", name=title, level=1, exact=True)).to_be_visible()
        expect(direct.get_by_role("heading", name=other["name"], exact=True)).to_have_count(0)
        expect(direct.get_by_role("navigation", name="検索結果", exact=True)).to_have_count(0)
        expect(direct.get_by_role("link", name="APIカタログへ戻る")).to_have_attribute(
            "href", "#/catalog"
        )
        for mode in ("light", "dark"):
            direct.get_by_role("combobox", name="表示モード").select_option(mode)
            expect(direct.locator("html")).to_have_attribute("data-mode", mode)
            preview = direct.locator(".usage-conditions")
            summary = preview.locator("summary")
            expect(preview).not_to_have_attribute("open", "")
            summary.press("Enter")
            for label, terms in (("基本版（検証）", sandbox_terms), ("本番", production_terms)):
                offer = preview.get_by_role("region", name=label, exact=True)
                expect(
                    offer.get_by_text(terms, exact=True), "[catalog-direct-current-offer]"
                ).to_be_visible()
            assert direct.evaluate(
                "document.documentElement.scrollWidth === innerWidth && scrollX === 0"
            )
            capture_image(
                request.node,
                f"catalog-offer/{theme}",
                direct,
                f"catalog-direct-{mode}",
                "検索履歴のないページで同じ商品と公開中の環境条件を表示",
            )
            summary.press("Enter")
    finally:
        direct.close()
