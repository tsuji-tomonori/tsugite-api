"""公開申請が提出時の承認順を維持し、設定変更は次の申請に適用されることを確かめる。"""

from httpx import Client
from playwright.sync_api import Page, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def approve_publication(page: Page, name: str, reason: str) -> None:
    """自分に届いた試験用の公開申請で、現在の段階だけを承認する。"""
    navigate(page, "届いた申請")
    page.get_by_role("link", name=name, exact=True).click()
    page.get_by_label("判断理由").fill(reason)
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="この段階を承認").click()
    expect(page.get_by_text("公開申請の判断を記録しました", exact=True)).to_be_visible()


def submit_publication(api: Client, owner: dict[str, str], name: str, slug: str) -> str:
    """隔離環境に商品を登録し、現在の設定で公開申請を出す。"""
    record = (
        api.post("/api/apis", headers=owner, json={**FORM, "name": name, "slug": slug})
        .raise_for_status()
        .json()
    )
    path = "/api/apis/" + record["id"]
    api.put(path + "/publication", params={"published": True}, headers=owner).raise_for_status()
    return path


def test_publication_keeps_submitted_order(portal_session: PortalSession) -> None:
    """設定変更前の申請は指名者から管理者の順、変更後の申請は管理者だけで審査できる。"""
    api, admin_page, capture = portal_session
    admin, owner = (headers(api, role) for role in ("admin", "provider"))
    policy = "/api/publication-policy"
    initial = api.get(policy, headers=admin).raise_for_status().json()
    assert initial["steps"] == ["admin"]
    steps = ["person/consumer", "admin"]
    api.put(
        policy,
        headers=admin,
        json={"revision": initial["revision"], "guidelines": "提供規約を最初に確認", "steps": steps},
    ).raise_for_status()
    old = submit_publication(api, owner, "変更前の試験商品", "review-before-policy")

    open_portal(api, admin_page, "管理者")
    navigate(admin_page, "届いた申請")
    admin_page.get_by_text("提供ガイドラインと公開承認の設定", exact=True).click()
    old_steps = admin_page.locator("#publication-steps select")
    expect(old_steps.nth(0)).to_have_value("person/consumer")
    expect(old_steps.nth(1)).to_have_value("admin")
    admin_page.locator("#publication-guidelines").fill("管理者が接続仕様を確認")
    admin_page.locator("#publication-steps").get_by_role("button", name="段階を削除").first.click()
    expect(old_steps).to_have_count(1)
    admin_page.get_by_role("button", name="提供ガイドラインと承認順を保存").click()
    expect(admin_page.get_by_text("提供ガイドラインと公開承認の順番を保存しました")).to_be_visible()
    policy_saved = api.get(policy, headers=admin).raise_for_status().json()
    assert policy_saved["guidelines"] == "管理者が接続仕様を確認"
    assert policy_saved["steps"] == ["admin"]
    if not old_steps.first.is_visible():
        admin_page.get_by_text("提供ガイドラインと公開承認の設定", exact=True).click()
    expect(old_steps).to_have_count(1)
    expect(old_steps.first).to_have_value("admin")
    capture(admin_page, "saved-next-review-policy", "管理者が次の公開申請の承認順を一段に変更")

    new = submit_publication(api, owner, "変更後の試験商品", "review-after-policy")
    assert api.get(new, headers=owner).raise_for_status().json()["publication_steps"] == ["admin"]
    assert api.get(old, headers=owner).raise_for_status().json()["publication_steps"] == steps
    browser = admin_page.context.browser
    assert browser is not None
    provider_page, designated_page = browser.new_page(), browser.new_page()
    try:
        open_portal(api, provider_page, "提供チーム")
        navigate(provider_page, "提供するAPI")
        provider_page.get_by_role("link", name="変更前の試験商品", exact=True).click()
        marker = provider_page.locator('li[aria-current="step"]')
        expect(marker).to_be_visible()
        expect(marker).to_contain_text("承認待ち")
        expect(
            provider_page.get_by_text("管理者（未到達）", exact=True),
            "[publication-submitted-order-kept]",
        ).to_be_visible()
        expect(provider_page.get_by_role("button", name="掲載を取り下げる")).to_have_count(0)
        capture(provider_page, "old-review-order-kept", "設定変更後も元の二段階を維持する申請")

        open_portal(api, designated_page, "利用チーム")
        approve_publication(designated_page, "変更前の試験商品", "提出時の提供規約を確認")
        row = api.get(old, headers=owner).raise_for_status().json()
        assert row["publication_position"] == 2 and row["publication_steps"] == steps
        assert not row["published"] and not row["releases"]
        provider_page.reload()
        expect(marker).to_have_text("管理者（承認待ち）", timeout=30_000)
        approve_publication(admin_page, "変更前の試験商品", "接続仕様を確認")
        approve_publication(admin_page, "変更後の試験商品", "新しい承認順で接続仕様を確認")
        for path in (old, new):
            published = api.get(path, headers=owner).raise_for_status().json()
            assert published["published"] and [
                release["number"] for release in published["releases"]
            ] == [1]
        provider_page.reload()
        expect(provider_page.get_by_role("button", name="掲載を取り下げる")).to_be_visible(
            timeout=30_000
        )
        capture(provider_page, "original-order-published", "提出時の順で最終承認を終えて公開した商品")
    finally:
        provider_page.close()
        designated_page.close()
