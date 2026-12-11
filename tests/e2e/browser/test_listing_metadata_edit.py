"""商品を編集するとき、名前や説明の変更が利用中の申請に影響しないことを確かめる。"""

from urllib.parse import urlsplit

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers, invocation_headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_name_edit_preserves_listing_and_requests(portal_session: PortalSession) -> None:
    """提供者が名前・説明だけを保存しても、掲載状態・承認済みの利用と審査中の申請は変わらない。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    asset, path, operation = approved(api, owner, user)
    pending = (
        api.post(
            path + "/requests",
            headers=user,
            json={"project": "finance", "environment": "production", "reason": "本番利用を検討"},
        )
        .raise_for_status()
        .json()
    )
    assert pending["status"] == "pending"
    before = api.get(path, headers=owner).raise_for_status().json()
    baseline = api.get("/api/requests", headers=user, params={"asset_id": asset}).raise_for_status()
    rights = {row["id"]: row["status"] for row in baseline.json()}
    assert set(rights.values()) == {"approved", "pending"} and len(rights) == 2

    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    page.get_by_role("button", name="内容を編集", exact=True).click()
    name = "棚卸在庫サービス"
    summary = "月末棚卸に使う在庫と保管場所を確認します。"
    page.get_by_label("API名", exact=True).fill(name)
    page.locator("#summary").fill(summary)
    page.once("dialog", lambda confirm: confirm.accept())
    with page.expect_response(
        lambda response: response.request.method == "PUT" and urlsplit(response.url).path == path
    ) as saved:
        page.get_by_role("button", name="変更を保存", exact=True).click()
    assert saved.value.ok
    expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="掲載を取り下げる", exact=True)).to_be_visible()
    after = api.get(path, headers=owner).raise_for_status().json()
    assert after["published"] and after["name"] == name and after["summary"] == summary
    assert after["releases"] == before["releases"]
    updated = api.get("/api/requests", headers=user, params={"asset_id": asset}).raise_for_status()
    assert {row["id"]: row["status"] for row in updated.json()} == rights
    assert api.get(operation, headers=invocation_headers(api, user)).status_code == 200
    capture(page, "edited-name-stays-published", "名前・説明の更新後も掲載中の商品")

    browser = page.context.browser
    assert browser is not None
    reader = browser.new_page()
    try:
        open_portal(api, reader, "利用チーム")
        navigate(reader, "自分の申請")
        open_asset = reader.get_by_role("button", name="APIを開く", exact=True)
        expect(open_asset, "[listing-metadata-keeps-use-link]").to_have_count(1)
        expect(reader.get_by_text("承認待ち", exact=True)).to_be_visible()
        capture(
            reader, "listing-edit-existing-rights", "名称変更後も開ける承認済みのAPIと承認待ちの本番申請"
        )
        open_asset.click()
        expect(reader.get_by_role("heading", name=name, exact=True)).to_be_visible()
    finally:
        reader.close()
