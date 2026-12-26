"""カタログでタグを絞る操作を、権限に沿った使い方ガイドから確認する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

VIEWS = tuple(
    pytest.param(
        width,
        theme,
        id=identifier,
        marks=pytest.mark.case_detail(f"幅{width}pxの{theme}でタグの見本と遷移先を確認する。"),
    )
    for identifier, width, theme in DEFAULT_CAPTURE_CASES
)


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_catalog_guide_entry_shows_tag(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """操作例のタグを強調し、同じ利用者が使えるカタログに遷移できる。"""
    api, page, _ = portal_session
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "使い方ガイド")
    lesson = page.locator("#lesson-apply")
    expect(lesson.locator("[data-guide-target]"), "[guide-lesson-tag]").to_have_attribute(
        "data-guide-target", "#filter-tag"
    )
    expect(lesson.locator("[data-guide-target]")).to_have_css("outline-style", "solid")
    expect(lesson.locator("#lesson-apply-search")).to_have_value("在庫")
    expect(lesson.get_by_role("link", name="カタログを開く")).to_have_attribute("href", "#/catalog")
    assert lesson.locator(".guide-preview").evaluate(
        "el => el.inert && el.scrollWidth <= el.clientWidth"
    )
    page.locator(".guide-start").locator('a[href="#/guide/apply"]').first.click()
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/guide/apply")
    preview = page.locator(".guide-preview").filter(
        has=page.locator('[data-guide-target="#filter-tag"]')
    )
    tag = preview.locator('[data-guide-target="#filter-tag"]')
    expect(tag).to_be_visible()
    expect(tag).to_have_css("outline-style", "solid")
    assert preview.evaluate("el => el.inert")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth && scrollX === 0")
    if width == 390:
        assert page.evaluate("innerWidth") == 390
    launch = page.get_by_role("button", name="「APIカタログ」を開く", exact=True)
    expect(launch).to_be_visible()
    capture_scene(request.node, page, 436, 4, "consumer", tag)
    capture_image(
        request.node,
        request.node.name,
        page,
        "catalog-guide-tag",
        "使い方ガイドのタグ検索の操作例",
    )
    launch.press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/catalog")
    expect(page.get_by_label("キーワードで検索")).to_be_visible()
    if width >= 1280:
        help_link = page.get_by_role("link", name="カタログの使い方", exact=True)
        expect(help_link).to_have_attribute("href", "#/guide/apply")
        help_link.press("Enter")
        expect(tag).to_be_visible()
