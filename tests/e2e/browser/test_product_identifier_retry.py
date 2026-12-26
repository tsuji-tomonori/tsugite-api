"""提供者が識別名の重複を直し、再ログイン後に下書きを保存する。"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色表示で識別名の重複を訂正する"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色表示で識別名の重複を訂正する"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("標準幅の明色表示で識別名の重複を訂正する"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("標準幅の暗色表示で識別名の重複を訂正する"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色表示で識別名の重複を訂正する"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色表示で識別名の重複を訂正する"),
        ),
    ],
)
def test_product_identifier_retry(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """形式違反と重複の識別名を直し、同じ提供者が再ログインした後に一度だけ保存する。"""
    api, page, capture = portal_session
    owner = headers(api, "provider")
    original = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    statuses: list[int] = []

    def created(response):
        return response.request.method == "POST" and urlsplit(response.url).path == "/api/apis"

    page.on("response", lambda response: statuses.append(response.status) if created(response) else None)
    attempts: list[str] = []
    assert (request.node.callspec.id, width, mode) in DEFAULT_CAPTURE_CASES
    page.on(
        "request",
        lambda outgoing: (
            attempts.append(outgoing.url)
            if outgoing.method == "POST" and urlsplit(outgoing.url).path == "/api/apis"
            else None
        ),
    )
    navigate(page, "提供するAPI")
    expect(
        page.get_by_role("table", name="API一覧").get_by_text(original["name"], exact=True)
    ).to_be_visible()
    entry = page.get_by_role("button", name="APIを登録", exact=True)
    expect(entry).to_be_visible()
    capture_scene(request.node, page, 444, 0, "provider", entry)
    entry.press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/register")
    expect(page.get_by_role("link", name="提供するAPIへ戻る")).to_have_attribute("href", "#/inventory")
    guidance = page.get_by_text("全商品で重複しない名前を指定してください。", exact=False)
    expect(guidance).to_be_visible()
    expect(guidance).to_contain_text("半角小文字の英字で始め、数字とハイフンも使えます。")
    expect(guidance).to_contain_text("設定後は変更できません。")
    name, slug, summary = (page.locator("#" + key) for key in ("name", "api-slug", "summary"))
    name.fill("識別名を訂正する在庫API")
    expect(page.locator("#preview-name"), "[registration-live-name]").to_have_text(
        "識別名を訂正する在庫API"
    )
    slug.fill("Stock_lookup")
    expect(page.locator("#slug-format"), "[registration-live-format]").to_contain_text("半角英小文字")
    expect(page.get_by_role("button", name="商品説明へ")).to_be_disabled()
    expect(page.locator("#preview-slug")).to_have_text("Stock_lookup")
    page.get_by_role("button", name="商品説明", exact=True).press("Enter")
    summary.fill("架空の倉庫の在庫を集計する。")
    page.get_by_role("button", name="接続先と仕様へ", exact=True).press("Enter")
    target = page.locator("#sandbox")
    target.select_option("sample-sandbox")
    save = page.get_by_role("button", name="下書きを保存", exact=True)
    save.press("Enter")
    expect(page.locator("#api-slug-error"), "[identifier-format-before-save]").to_contain_text(
        "半角英小文字で始め"
    )
    expect(slug).to_have_attribute("aria-invalid", "true")
    expect(slug).to_have_attribute("aria-describedby", re.compile(r"(?:^|\s)api-slug-error(?:\s|$)"))
    expect(slug).to_have_value("Stock_lookup")
    expect(name).to_have_value("識別名を訂正する在庫API")
    expect(summary).to_have_value("架空の倉庫の在庫を集計する。")
    expect(target).to_have_value("sample-sandbox")
    assert attempts == [] and statuses == []
    page.locator('#listing-errors a[href="#api-slug"]').press("Enter")
    expect(slug).to_be_focused()
    error = page.locator("#api-slug-error")
    control, note = slug.bounding_box(), error.bounding_box()
    assert control and note and note["y"] >= control["y"] + control["height"]
    capture(page, "identifier-format", "形式違反を欄の近くに表示し、ほかの入力を保持")
    capture_scene(request.node, page, 444, 9, "provider", error)
    slug.fill("stock-corrected")
    expect(slug).to_be_focused()
    expect(slug).to_have_value("stock-corrected")
    expect(error).to_have_count(0)
    expect(slug).not_to_have_attribute("aria-invalid", "true")
    expect(page.locator("#listing-errors"), "[identifier-old-summary-clears]").to_be_hidden()
    expect(name).to_have_value("識別名を訂正する在庫API")
    expect(summary).to_have_value("架空の倉庫の在庫を集計する。")
    expect(target).to_have_value("sample-sandbox")
    assert attempts == [] and statuses == []
    capture_scene(request.node, page, 444, 13, "provider", slug)
    slug.fill(original["slug"])
    page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
    with page.expect_response(created) as conflict:
        save.click()
    assert conflict.value.status == 409
    expect(page.get_by_text("このAPI識別名はすでに使われています", exact=False).first).to_be_visible()
    expect(slug).to_have_value(original["slug"])
    expect(name).to_have_value("識別名を訂正する在庫API")
    expect(summary).to_have_value("架空の倉庫の在庫を集計する。")
    expect(target).to_have_value("sample-sandbox")
    page.locator('#listing-errors a[href="#api-slug"]').press("Enter")
    expect(slug).to_be_focused()
    capture(page, "duplicate-identifier", "重複した識別名と保持された登録内容")
    slug.fill("stock-corrected")
    page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")

    def expire(route: Route) -> None:
        """作成前にセッションが切れた応答だけを合成する。"""
        route.fulfill(status=401, json={"detail": "ログインしてください"})

    page.route("**/api/apis", expire, times=1)
    with page.expect_response(created) as expired:
        save.click()
    assert expired.value.status == 401
    page.get_by_role("button", name="提供チーム", exact=True).click()
    expect(name).to_have_value("識別名を訂正する在庫API")
    expect(slug).to_have_value("stock-corrected")
    expect(summary).to_have_value("架空の倉庫の在庫を集計する。")
    expect(target).to_have_value("sample-sandbox")
    capture(page, "identifier-resumed", "同じ提供者が再ログインして修正を再開")
    with page.expect_response(created) as result:
        save.click()
    assert result.value.status == 201
    saved = result.value.json()
    assert saved["id"] != original["id"]
    persisted = api.get(f"/api/apis/{saved['id']}", headers=owner).raise_for_status().json()
    assert (persisted["slug"], persisted["name"], persisted["summary"], persisted["published"]) == (
        "stock-corrected",
        "識別名を訂正する在庫API",
        "架空の倉庫の在庫を集計する。",
        False,
    )
    assert persisted["bindings"]["sandbox"] == "sample-sandbox"
    assert len(attempts) == 3 and statuses == [409, 401, 201]
    existing = api.get(f"/api/apis/{original['id']}", headers=owner).raise_for_status().json()
    assert (existing["slug"], existing["name"], existing["revision"]) == (
        original["slug"],
        original["name"],
        original["revision"],
    )
    page.get_by_role("button", name="内容を編集", exact=True).click()
    expect(page.locator("#api-slug")).to_have_count(0)
    expect(page.get_by_text("API識別名　stock-corrected", exact=True)).to_be_visible()
    capture(page, "identifier-fixed", "保存後は識別名を変更できないことを確認")
