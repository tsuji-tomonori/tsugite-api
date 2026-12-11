"""承認済みAPIで、使える商品・環境・操作と利用権の変化を画面から確認する。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, SPEC, headers, publish_asset
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_approved_scope_choices_follow_person_and_operation(portal_session: PortalSession) -> None:
    """本人の承認商品と操作に応じたキーを選び、取り消した後は一覧から対象が消える。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, role) for role in ("provider", "consumer"))
    second_operation = {"get": {"responses": {"200": {"description": "集計"}}}}
    spec = {**SPEC, "paths": {**SPEC["paths"], "/totals": second_operation}}
    products = []
    for name, slug in (("承認済み在庫", "approved-stock"), ("未申請の在庫", "unused-stock")):
        asset = (
            api.post("/api/apis", headers=owner, json={**FORM, "name": name, "slug": slug, "spec": spec})
            .raise_for_status()
            .json()["id"]
        )
        publish_asset(api, "/api/apis/" + asset, owner).raise_for_status()
        products.append(asset)
    asset = products[0]
    request = (
        api.post(
            "/api/apis/" + asset + "/requests",
            headers=consumer,
            json={
                "personal": True,
                "project": "finance",
                "environment": "sandbox",
                "reason": "個人の棚卸し",
            },
        )
        .raise_for_status()
        .json()
    )
    decision = "/api/requests/" + request["id"]
    right = (
        api.post(
            decision,
            headers=owner,
            json={"action": "approve", "revision": request["revision"], "reason": "対象を確認"},
        )
        .raise_for_status()
        .json()
    )
    for name, operation in (("照会用の個人キー", "GET /items"), ("集計用の個人キー", "GET /totals")):
        api.post(
            "/api/credentials",
            headers=consumer,
            json={
                "project": "finance",
                "name": name,
                "kind": "personal",
                "mode": "bearer",
                "api_ids": [asset],
                "operations": {asset: [operation]},
            },
        ).raise_for_status()

    open_portal(api, page, "利用チーム")
    navigate(page, "APIクライアント")
    product = page.get_by_label("API商品", exact=True)
    expect(product.locator("option")).to_have_text(["選んでください", "承認済み在庫"])
    product.select_option(value=asset)
    operation = page.get_by_label("OpenAPIの操作", exact=True)
    key = page.get_by_label("認証情報・プロジェクト・環境", exact=True)
    operation.select_option("GET /totals")
    expect(key.locator("option"), "[console-shows-operation-scope]").to_have_text(
        ["集計用の個人キー（個人） · finance · 検証 · 短期Bearer"]
    )
    operation.select_option("GET /items")
    expect(key.locator("option"), "[console-shows-operation-scope]").to_have_text(
        ["照会用の個人キー（個人） · finance · 検証 · 短期Bearer"]
    )
    path = "/api/invoke/approved-stock/sandbox/finance/items"
    expect(page.locator("#console-destination")).to_have_text("GET " + path)
    capture(
        page,
        "approved-scope-menu",
        "本人用のキー、承認された商品・プロジェクト・環境、選択した操作を確認",
    )
    with page.expect_response(lambda response: response.url.endswith(path)) as response:
        page.get_by_role("button", name="この操作を実行", exact=True).click()
    assert response.value.status == 200
    expect(page.locator("#console-call-response")).to_contain_text("HTTP 200")
    capture(page, "approved-scope-response", "承認された範囲で通常の照会に成功")

    browser = page.context.browser
    assert browser is not None
    other = browser.new_page(viewport=page.viewport_size)
    open_portal(api, other, "監査担当")
    navigate(other, "APIクライアント")
    empty = "利用が承認されたAPIはありません。"
    expect(other.get_by_text(empty, exact=True)).to_be_visible()
    capture(other, "approved-scope-other", "別の利用者には本人の承認が引き継がれない")
    other.close()

    api.post(
        decision,
        headers=owner,
        json={"action": "revoke", "revision": right["revision"], "reason": "利用完了"},
    ).raise_for_status()
    page.reload()
    expect(page.get_by_text(empty, exact=True)).to_be_visible()
    capture(page, "approved-scope-revoked", "取り消し後は承認済みAPIの一覧に表示しない")
