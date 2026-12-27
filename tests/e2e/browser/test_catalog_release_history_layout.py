"""同じ公開商品の変更履歴と、現在の利用条件を画面上で区別する。"""

from copy import deepcopy

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate, open_product_page

__all__ = ["portal_session"]


def test_catalog_release_history_keeps_current_conditions(portal_session: PortalSession) -> None:
    """同じ商品の操作、現行の利用条件、変更履歴を固有URLで開き、再読込や履歴移動でも選択を保つ。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    title = "倉庫在庫照会"
    previous, current = "旧版は倉庫番号を入力", "現行版は倉庫コードを入力"
    form = {
        **deepcopy(FORM),
        "name": title,
        "offers": {"sandbox": {"route": "provider", "terms": previous}},
    }
    resource, before = publish(api, owner, form)
    form["spec"]["info"]["version"] = "2.0"
    form["spec"]["paths"]["/health"] = deepcopy(form["spec"]["paths"]["/items"])
    form["offers"]["sandbox"]["terms"] = current
    api.put(
        resource, headers=owner, params={"revision": before["revision"]}, json=form
    ).raise_for_status()
    publish_asset(api, resource, owner).raise_for_status()
    published = api.get(resource, headers=user).raise_for_status().json()
    assert published["id"] == before["id"]
    assert published["spec"]["info"]["version"] == "2.0"
    assert published["offers"]["sandbox"]["terms"] == current

    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    page.get_by_role("link", name=title, exact=True).press("Enter")
    address = str(api.base_url).rstrip("/") + "/#/api/" + published["id"]
    heading = page.get_by_role("heading", name=title, level=1, exact=True)
    expect(heading).to_be_visible()
    tabs = page.get_by_role("navigation", name="商品の情報", exact=True)
    expect(tabs.get_by_role("link")).to_have_text(["API操作", "利用条件", "変更履歴"])
    current_tab = tabs.locator('[aria-current="page"]')
    expect(current_tab).to_have_text("API操作")
    operations = page.locator("#api-operations")
    conditions = page.locator(".usage-conditions")
    expect(operations).to_be_visible()
    expect(conditions).to_have_count(0)
    open_product_page(page, "利用条件")
    expect(operations).to_have_count(0)
    expect(conditions.get_by_text(current, exact=True)).to_be_visible()
    region = page.get_by_role("region", name="公開版の変更履歴", exact=True)
    table = region.get_by_role("table")
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 844})
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "false" if width <= 780 else "true"
        )
        for theme in ("light", "dark"):
            page.get_by_label("表示モード").select_option(theme)
            expect(page.locator("html")).to_have_attribute("data-mode", theme)
            expect(region).to_have_count(0)
            tab_position = tabs.bounding_box()
            open_product_page(page, "変更履歴")
            expect(conditions, "[catalog-page-isolation]").to_have_count(0)
            expect(operations).to_have_count(0)
            expect(page).to_have_url(address + "?view=releases")
            expect(heading).to_be_visible()
            assert tabs.bounding_box() == tab_position, "[catalog-page-navigation-position]"
            expect(table.get_by_role("columnheader")).to_have_text(
                ["公開版", "公開日", "APIバージョン", "OpenAPI", "変更内容", "提供者の説明"]
            )
            version_one = table.get_by_role("row").filter(
                has=page.get_by_role("rowheader", name="第1版", exact=True)
            )
            version_two = table.get_by_role("row").filter(
                has=page.get_by_role("rowheader", name="第2版", exact=True)
            )
            expect(version_one.get_by_role("cell", name="1.0", exact=True)).to_be_visible()
            expect(version_two.get_by_role("cell", name="2.0", exact=True)).to_be_visible()
            delta = version_two.get_by_role("listitem").filter(has_text="GET /health")
            expect(delta).to_be_visible()
            expect(version_one.get_by_text("GET /health", exact=True)).to_have_count(0)
            if width == 390:
                region.focus()
                region.press("Home")
                assert region.evaluate("el => el.scrollLeft") == 0
                region.press("End")
                assert region.evaluate("el => el.scrollLeft") > 0, (
                    "[release-history-end] キーボードで横に長い変更履歴の末尾まで移動できる"
                )
                assert delta.evaluate("""el => {
                    const item = el.getBoundingClientRect();
                    const region = el.closest('[role="region"]').getBoundingClientRect();
                    return item.left < region.right && item.right > region.left;
                }"""), "[release-current-delta-visible]"
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth && scrollX === 0")
            capture(
                page,
                f"release-history-{width}-{theme}",
                "選んだ商品の公開版と変更内容を履歴ページで確認",
            )
            open_product_page(page, "利用条件")
            expect(page).to_have_url(address + "?view=conditions")
            expect(conditions.get_by_text(current, exact=True)).to_be_visible()
            expect(conditions.get_by_text(previous, exact=True)).to_have_count(0)
            expect(region).to_have_count(0)

    page.go_back()
    expect(current_tab).to_have_text("変更履歴")
    expect(region).to_be_visible()
    page.go_forward()
    expect(current_tab).to_have_text("利用条件")
    page.reload()
    expect(current_tab).to_have_text("利用条件", timeout=30000)
    expect(conditions.get_by_text(current, exact=True)).to_be_visible()
    open_product_page(page, "API操作")
    expect(page).to_have_url(address)
    expect(operations).to_be_visible()
    expect(region).to_have_count(0)
    expect(conditions).to_have_count(0)
    assert api.get(resource, headers=user).raise_for_status().json() == published
