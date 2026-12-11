"""分類辞書を更新しても、カタログのタグは商品の次の公開まで変わらないことを確かめる。"""

from playwright.sync_api import Page, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def save_dictionary(page: Page, value: str) -> None:
    """属性一覧から商品分類の名前と代表語を保存する。"""
    page.locator("#product-tag-dictionary").fill(value)
    with page.expect_response(
        lambda response: (
            response.request.method == "PUT" and response.url.endswith("/api/workspace/product-tags")
        )
    ) as saved:
        page.get_by_role("button", name="分類辞書を保存", exact=True).click()
    assert saved.value.ok
    expect(page.get_by_text("商品タグの分類辞書を保存しました", exact=True)).to_be_visible()


def test_catalog_reclassifies_only_on_publication(portal_session: PortalSession) -> None:
    """再公開まで検索分類を保ち、次の公開だけで自動タグを入れ替えて手動タグは残す。"""
    api, admin_page, capture = portal_session
    owner, admin, user = (headers(api, role) for role in ("provider", "admin", "consumer"))
    open_portal(api, admin_page, "管理者")
    navigate(admin_page, "属性一覧")
    save_dictionary(admin_page, "棚卸業務｜棚卸\n発送業務｜送り状")
    revision = (
        api.get("/api/workspace", headers=admin).raise_for_status().json()["product_tags"]["revision"]
    )
    records = (
        ("出荷照会", "outbound-study", "棚卸と送り状の確認に使う", []),
        ("仕分照会", "sorting-study", "棚卸と送り状の確認に使う", ["提供者指定"]),
        ("気象照会", "weather-study", "観測値を確認する", []),
    )
    paths = []
    for name, slug, summary, tags in records:
        form = {**FORM, "name": name, "slug": slug, "summary": summary, "tags": tags}
        draft = api.post("/api/apis", headers=owner, json=form).raise_for_status().json()
        assert draft["tags"] == tags
        path = "/api/apis/" + draft["id"]
        paths.append(path)
        publish_asset(api, path, owner, admin).raise_for_status()
    automatic, manual, unrelated = paths
    assert set(api.get(automatic, headers=user).raise_for_status().json()["tags"]) == {
        "棚卸業務",
        "発送業務",
    }
    assert api.get(manual, headers=user).raise_for_status().json()["tags"] == ["提供者指定"]
    assert api.get(unrelated, headers=user).raise_for_status().json()["tags"] == []

    save_dictionary(admin_page, "新しい発送分類｜送り状")
    config = api.get("/api/workspace", headers=admin).raise_for_status().json()["product_tags"]
    assert config["revision"] == revision + 1 and config["definitions"] == {"新しい発送分類": "送り状"}
    capture(admin_page, "classification-dictionary-saved", "次の公開から使う商品分類辞書を保存した")

    browser = admin_page.context.browser
    assert browser is not None
    catalog = browser.new_page()
    try:
        open_portal(api, catalog, "利用チーム")
        navigate(catalog, "APIカタログ")
        row = catalog.get_by_role("row").filter(has_text="出荷照会")
        expect(row, "[catalog-keeps-live-tags]").to_contain_text("棚卸業務")
        expect(row).to_contain_text("発送業務")
        expect(row).not_to_contain_text("新しい発送分類")
        catalog.locator(".list-disclosure summary").click()
        selection = catalog.get_by_label("タグ", exact=True)
        search = catalog.get_by_role("button", name="検索", exact=True)
        selection.select_option(label="棚卸業務")
        search.click()
        expect(catalog.get_by_role("row").filter(has_text="仕分照会")).to_have_count(0)
        expect(row).to_be_visible()
        capture(catalog, "classification-before-republish", "辞書を更新しても旧タグで検索できる商品")
        if not selection.is_visible():
            catalog.locator(".list-disclosure summary").click()
        selection.select_option("")
        search.click()
        expect(catalog.get_by_role("row").filter(has_text="仕分照会")).to_be_visible()
        for path in (automatic, manual):
            api.put(path + "/publication", headers=owner, params={"published": False}).raise_for_status()
            publish_asset(api, path, owner, admin).raise_for_status()

        catalog.reload()
        expect(row, "[catalog-uses-republished-tags]").to_contain_text("新しい発送分類", timeout=30_000)
        expect(row).not_to_contain_text("棚卸業務")
        expect(catalog.get_by_role("row").filter(has_text="仕分照会")).to_contain_text("提供者指定")
        catalog.locator(".list-disclosure summary").click()
        expect(selection.get_by_role("option", name="棚卸業務", exact=True)).to_have_count(0)
        selection.select_option(label="新しい発送分類")
        search.click()
        expect(row).to_be_visible()
        expect(catalog.get_by_role("row").filter(has_text="仕分照会")).to_have_count(0)
        expect(catalog.get_by_role("row").filter(has_text="気象照会")).to_have_count(0)
        capture(catalog, "classification-after-republish", "再公開した1件が新しいタグで見つかる")
    finally:
        catalog.close()
