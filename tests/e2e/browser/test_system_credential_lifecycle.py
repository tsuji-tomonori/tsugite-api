"""リーダーが発行したシステム認証の更新と失効を、合成データの同期した画面で確認する。"""

import re
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Locator, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import choose_view, navigate
from tests.support.screenshots import PRIVATE_CONTEXTS, capture_scene

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色でリーダーのシステム認証を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色でリーダーのシステム認証を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色でリーダーのシステム認証を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色でリーダーのシステム認証を確認する。"),
        ),
    ),
)
def test_project_leader_rotates_and_retires_system_credential(
    portal_session: PortalSession, width: int, theme: str
) -> None:
    """発行・更新・失効を画面で行い、合成データの呼び出しでは現行の資格だけを使える。"""
    api, page, capture = portal_session
    provider, user, admin = (headers(api, role) for role in ("provider", "consumer", "admin"))
    _, _, path = approved(api, provider, user)
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance", "subject": "consumer", "title": "担当", "leader": True},
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 960})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    page.on("dialog", lambda dialog: dialog.accept())
    navigate(page, "APIキー")
    page.add_style_tag(
        content="#credential-value-secret,#credential-value-token{color:transparent!important}"
    )
    page.get_by_role("link", name="APIキーを作成", exact=True).click()
    page.get_by_label("発行先プロジェクト").select_option("finance")
    page.get_by_role("button", name="発行条件を確認").click()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    name = "無人集計の動作確認"
    page.get_by_label("APIキーの名前").fill(name)
    choose_view(page, "cred-mode", "system")
    expect(page.get_by_label("APIキーの所有者")).to_be_disabled()
    note = page.locator("#cred-note-system")
    expect(note).to_be_visible()
    expect(note).to_contain_text("クライアント認証情報は失効させるまで利用でき")
    expect(note).to_contain_text("必要なときにアクセストークンを取得")
    page.get_by_label("対象APIの選び方").select_option("selected")
    page.locator("#cred-api-list").get_by_label("在庫", exact=True).check()
    page.get_by_label("トークンの有効期限（分）").fill("2")
    page.get_by_label("更新を開始できる経過時間（分）").fill("1")
    capture(page, "system-issue-ready", "リーダーがシステム認証と対象、発行するトークンの時間を確認")
    secret = page.locator("#credential-value-secret")

    def read_and_close(trigger: Locator, operation: str, *, issued: bool = False) -> tuple[str, str]:
        # 失敗時も、秘密を閉じたことを確認するまでは撮影も本文の記録もしない。
        PRIVATE_CONTEXTS.add(page.context)
        try:
            trigger.click()
            expect(secret).to_have_count(0)
            page.get_by_role("button", name="秘密の値を表示", exact=True).click()
            expect(secret).to_be_visible()
            value = secret.inner_text()
            client = (
                page.locator("#credential-value-client-id").inner_text().split("　", 1)[1]
                if issued
                else ""
            )
            page.get_by_role("button", name="秘密の表示を閉じる").click()
            expect(secret).to_have_count(0)
        except Exception:
            pytest.fail(f"{operation}：資格の表示と安全な閉じ方を確認できませんでした。", pytrace=False)
        PRIVATE_CONTEXTS.discard(page.context)
        return value, client

    first, client_id = read_and_close(
        page.get_by_role("button", name="APIキーを発行", exact=True), "発行", issued=True
    )
    client = page.get_by_role("row").filter(has=page.get_by_role("rowheader", name=name, exact=True))
    expect(client).to_contain_text("トークン有効期限 2分　更新開始 1分後")
    rotate = client.get_by_role("button", name="シークレットを更新", exact=True)
    expect(rotate, "[system-credential-can-rotate]").to_be_enabled()
    capture(page, "system-credential-actions", "秘密を閉じて、発行したシステム認証の更新操作を確認")

    def exchange(value: str) -> httpx.Response:
        return api.post("/api/auth/token", json={"client_id": client_id, "client_secret": value})

    def invocation_status(token: str) -> int:
        return api.get(path, headers={"Authorization": "Bearer " + token}).status_code

    previous = exchange(first).raise_for_status().json()
    prior_ttl = previous["expires_in"]
    prior_status = invocation_status(previous["access_token"])
    assert 0 < prior_ttl <= 120
    assert 200 <= prior_status < 300
    replacement, _ = read_and_close(rotate, "更新")
    changed = replacement != first
    older_exchange_status = exchange(first).status_code
    older_invocation_status = invocation_status(previous["access_token"])
    assert changed, "更新した資格は旧資格と異なる"
    assert older_exchange_status == 401
    assert older_invocation_status in (401, 403)
    current = exchange(replacement).raise_for_status().json()
    current_ttl = current["expires_in"]
    current_status = invocation_status(current["access_token"])
    assert 0 < current_ttl <= 120
    assert 200 <= current_status < 300
    capture(page, "system-credential-rotated", "新しい資格で確認し、秘密を閉じた後の一覧")

    client.get_by_role("button", name="APIキーを失効", exact=True).click()
    expect(client.get_by_text("失効済み", exact=False)).to_be_visible()
    retired_exchange_status = exchange(replacement).status_code
    retired_invocation_status = invocation_status(current["access_token"])
    assert retired_exchange_status == 401
    assert retired_invocation_status in (401, 403)
    capture(page, "system-credential-retired", "失効後に一覧で状態を確認")


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390pxの明色で発行前画面を開く。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("390pxの暗色で発行前画面を開く。"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("1280pxの明色で発行前画面を開く。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("1280pxの暗色で発行前画面を開く。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440pxの明色で発行前画面を開く。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("1440pxの暗色で発行前画面を開く。"),
        ),
    ],
)
def test_leader_prepares_approved_system_credential_without_issuing(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """同じ承認済み環境でシステム認証を準備し、取消後に発行結果を秘密なしで確認する。"""
    api, page, capture = portal_session
    provider, user, admin = (headers(api, role) for role in ("provider", "consumer", "admin"))
    asset, _, _ = approved(api, provider, user)
    approved_rows = api.get("/api/requests", headers=user).raise_for_status().json()
    assert any(
        (row["asset_id"], row["environment"], row["project"], row["status"], row.get("subject"))
        == (asset, "sandbox", "finance", "approved", None)
        for row in approved_rows
    )
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance", "subject": "consumer", "title": "担当", "leader": True},
    ).raise_for_status()
    keys_before = api.get("/api/keys", headers=user).raise_for_status().json()
    writes: list[str] = []
    page.on(
        "request",
        lambda req: (
            writes.append(req.method)
            if req.method != "GET"
            and re.match(r"/api/(?:keys|credentials|auth/token)(?:/|$)", urlsplit(req.url).path)
            else None
        ),
    )
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "APIキー")
    page.get_by_role("link", name="APIキーを作成", exact=True).press("Enter")
    project = page.get_by_label("発行先プロジェクト", exact=True)
    project.select_option("finance")
    with page.expect_response("**/api/credentials/options?project=finance") as loaded:
        page.get_by_role("button", name="発行条件を確認", exact=True).press("Enter")
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    options = loaded.value.json()
    assert loaded.value.ok and options["may_manage"]
    assert any((row["id"], row["name"]) == (asset, "在庫") for row in options["assets"])
    mode = page.get_by_label("認証方式", exact=True)
    choose_view(page, "cred-mode", "system")
    expect(mode).to_have_value("system")
    owner = page.get_by_label("APIキーの所有者", exact=True)
    expect(owner).to_have_value("shared")
    expect(owner).to_be_disabled()
    selected = page.get_by_label("共有する対象API", exact=True)
    grant = page.locator("#cred-quick-shared .credential-grant")
    expect(grant).to_be_hidden()
    selected.select_option(label="在庫　/　検証")
    expect(grant).to_be_visible()
    expect(grant).to_contain_text("承認済み")
    expect(page.locator("#cred-quick-personal .credential-grant")).to_be_hidden()
    page.get_by_label("対象APIの選び方", exact=True).select_option("environment")
    expect(grant).to_be_hidden()
    product = page.locator("#cred-api-list").get_by_label("在庫", exact=True)
    product.check()
    expect(product).to_be_checked()
    environment = page.get_by_label("在庫：共有で使う環境", exact=True)
    environment.select_option("sandbox")
    expect(environment).to_have_value("sandbox")
    field = page.get_by_label("APIキーの名前", exact=True)
    field.focus()
    expect(field).to_be_focused()
    expect(field).to_have_value("")
    expect(page.locator("#cred-note-system")).to_contain_text("必要なときにアクセストークンを取得")
    expect(page.get_by_role("button", name="APIキーを発行", exact=True)).to_be_visible()
    assert not writes and page.locator('[id^="credential-value-"]').count() == 0
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture_scene(request.node, page, 449, 12, "leader", field)
    capture(page, "leader-system-before-issue", "最終承認後の同じ商品でシステム認証を準備する。未発行。")
    page.get_by_role("link", name="キャンセル", exact=True).press("Enter")
    expect(page).to_have_url(re.compile("/#/keys$"))
    assert not writes
    assert api.get("/api/keys", headers=user).raise_for_status().json() == keys_before

    page.get_by_role("link", name="APIキーを作成", exact=True).press("Enter")
    project.select_option("finance")
    with page.expect_response("**/api/credentials/options?project=finance") as refreshed:
        page.get_by_role("button", name="発行条件を確認", exact=True).press("Enter")
    assert refreshed.value.ok
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    choose_view(page, "cred-mode", "system")
    page.get_by_label("対象APIの選び方", exact=True).select_option("environment")
    product.check()
    environment.select_option("sandbox")
    field.fill("夜間集計（合成）")
    with page.expect_response(
        lambda res: res.request.method == "POST" and urlsplit(res.url).path == "/api/credentials"
    ) as issued:
        page.get_by_role("button", name="APIキーを発行", exact=True).press("Enter")
    assert issued.value.status == 201
    assert issued.value.request.post_data_json["environments"] == {asset: "sandbox"}
    receipt = page.get_by_role("region", name="発行・取得結果", exact=True)
    expect(receipt.get_by_text("許可した環境　検証", exact=True)).to_be_visible()
    ttl = receipt.get_by_text(re.compile("^設定した有効期間"))
    expect(ttl).to_contain_text("60分")
    expect(receipt.get_by_role("button", name="秘密の値を表示")).to_be_visible()
    expect(receipt.locator("#credential-value-secret, #credential-value-token")).to_have_count(0)
    assert writes == ["POST"]
    capture_scene(request.node, page, 449, 17, "leader", ttl)
    capture(page, "scoped-system-receipt", "設定した短期トークンの有効期間と検証環境。秘密は伏せる。")
