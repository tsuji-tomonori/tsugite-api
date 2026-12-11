"""リーダーが発行したシステム認証の更新と失効を、合成データの同期した画面で確認する。"""

import httpx
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_project_leader_rotates_and_retires_system_credential(portal_session: PortalSession) -> None:
    """発行・更新・失効を画面で行い、合成データの呼び出しでは現行の資格だけを使える。"""
    api, page, capture = portal_session
    provider, user, admin = (headers(api, role) for role in ("provider", "consumer", "admin"))
    _, _, path = approved(api, provider, user)
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance", "subject": "consumer", "title": "担当", "leader": True},
    ).raise_for_status()
    open_portal(api, page, "利用チーム")
    page.set_viewport_size({"width": 1360, "height": 1050})
    page.on("dialog", lambda dialog: dialog.accept())
    navigate(page, "APIキー")
    page.add_style_tag(
        content="#credential-value-secret,#credential-value-token{color:transparent!important}"
    )
    page.get_by_role("link", name="APIキーを作成", exact=True).click()
    page.get_by_label("発行先プロジェクト").select_option("finance")
    page.get_by_role("button", name="発行条件を確認").click()
    name = "無人集計の動作確認"
    page.get_by_label("APIキーの名前").fill(name)
    page.get_by_label("認証方式", exact=True).select_option("system")
    expect(page.get_by_label("APIキーの所有者")).to_be_disabled()
    page.get_by_label("対象APIの選び方").select_option("selected")
    page.locator("#cred-api-list").get_by_label("在庫", exact=True).check()
    page.get_by_label("トークンの有効期限（分）").fill("2")
    page.get_by_label("更新を開始できる経過時間（分）").fill("1")
    capture(page, "system-issue-ready", "リーダーがシステム認証と対象、発行するトークンの時間を確認")
    page.get_by_role("button", name="APIキーを発行", exact=True).click()
    secret = page.locator("#credential-value-secret")
    expect(secret).to_be_visible()
    first = secret.inner_text()
    client_id = page.locator("#credential-value-client-id").inner_text().split("　", 1)[1]
    page.get_by_role("button", name="秘密の表示を閉じる").click()
    expect(secret).to_have_count(0)
    client = page.get_by_role("row").filter(has=page.get_by_role("rowheader", name=name, exact=True))
    rotate = client.get_by_role("button", name="シークレットを更新", exact=True)
    expect(rotate, "[system-credential-can-rotate]").to_be_enabled()
    capture(page, "system-credential-actions", "秘密を閉じて、発行したシステム認証の更新操作を確認")

    def exchange(value: str) -> httpx.Response:
        return api.post("/api/auth/token", json={"client_id": client_id, "client_secret": value})

    previous = exchange(first).raise_for_status().json()
    assert 0 < previous["expires_in"] <= 120
    assert api.get(path, headers={"Authorization": "Bearer " + previous["access_token"]}).is_success
    rotate.click()
    expect(secret).to_be_visible()
    replacement = secret.inner_text()
    page.get_by_role("button", name="秘密の表示を閉じる").click()
    expect(secret).to_have_count(0)
    assert replacement != first
    assert exchange(first).status_code == 401
    assert api.get(
        path, headers={"Authorization": "Bearer " + previous["access_token"]}
    ).status_code in (
        401,
        403,
    )
    current = exchange(replacement).raise_for_status().json()
    assert 0 < current["expires_in"] <= 120
    assert api.get(path, headers={"Authorization": "Bearer " + current["access_token"]}).is_success
    capture(page, "system-credential-rotated", "新しい資格で確認し、秘密を閉じた後の一覧")

    client.get_by_role("button", name="APIキーを失効", exact=True).click()
    expect(client.get_by_text("失効済み", exact=False)).to_be_visible()
    assert exchange(replacement).status_code == 401
    assert api.get(path, headers={"Authorization": "Bearer " + current["access_token"]}).status_code in (
        401,
        403,
    )
    capture(page, "system-credential-retired", "失効後に一覧で状態を確認")
