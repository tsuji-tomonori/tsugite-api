"""原本の提供者宛て問い合わせを、明示共有から本人の回答確認まで照合する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            width, theme, id=case, marks=pytest.mark.case_detail(f"{width}pxの{theme}で担当を確認")
        )
        for case, width, theme in DEFAULT_CAPTURE_CASES
    ],
)
def test_provider_reads_only_assigned_opt_in_inquiry(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """商品の明示共有・管理者の割当・担当者の回答・本人の読戻しを同じ受付で確認する。"""
    api, page, _ = portal_session
    product = "合成の配送状況API"
    title = "配送状況の確認方法"
    question = "対象APIの参照操作を教えてください。"
    answer = "操作の一覧から対象を選んでください。"
    path = "/api/provider-inquiries"
    _, asset = publish(
        api, headers(api, "provider"), {**FORM, "name": product, "slug": "provider-question"}
    )
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    page.get_by_role("link", name=product, exact=True).press("Enter")
    page.get_by_role("link", name="提供元に問い合わせる", exact=True).press("Enter")
    expect(page.get_by_text("対象API：" + product, exact=True)).to_be_visible()
    page.get_by_label("件名（必須）", exact=True).fill(title)
    page.get_by_label("問い合わせ内容（必須）", exact=True).fill(question)
    page.get_by_label("この提供元の割当担当者に件名と本文を共有する", exact=True).check()
    with page.expect_response(
        lambda response: urlsplit(response.url).path == path and response.request.method == "POST"
    ) as sent:
        page.get_by_role("button", name="提供元に送信", exact=True).press("Enter")
    assert sent.value.ok
    key = sent.value.json()["inquiry_id"]
    assert sent.value.json()["asset_id"] == asset["id"]
    before = api.get(path + "/" + key, headers=headers(api, "provider"))
    assert before.status_code == 404

    browser = page.context.browser
    assert browser is not None
    with browser.new_context(viewport={"width": width, "height": 844}) as operator:
        admin = operator.new_page()
        open_portal(api, admin, "管理者")
        navigate(admin, "自分の対応待ち")
        toggle = admin.get_by_role("button", name="ナビゲーション", exact=True)
        if toggle.get_attribute("aria-expanded") == "false":
            toggle.click()
        rail = admin.get_by_role("navigation", name="ポータル", exact=True)
        target = rail.get_by_role("link", name="提供元への問い合わせ", exact=True)
        if not target.is_visible():
            rail.get_by_role("link", name="タスク", exact=True).click()
        with admin.expect_response(lambda response: response.url.endswith("/me")):
            target.press("Enter")
        expect(admin.get_by_role("heading", name="提供元への問い合わせ", level=1)).to_be_visible()
        expect(admin.locator("#app")).not_to_have_attribute("aria-busy", "true")
        admin.get_by_role("link", name="担当を設定", exact=True).click()
        admin.get_by_role("link", name=product, exact=True).press("Enter")
        admin.get_by_label("担当者", exact=True).select_option("provider")
        with admin.expect_response(
            lambda response: (
                urlsplit(response.url).path == f"{path}/{key}/assignment"
                and response.request.method == "PUT"
            )
        ) as assignment:
            admin.get_by_role("button", name="担当を保存", exact=True).press("Enter")
        assert assignment.value.ok

    with browser.new_context(viewport={"width": width, "height": 844}) as supplier:
        provider = supplier.new_page()
        open_portal(api, provider, "提供チーム")
        provider.get_by_label("表示モード").select_option(theme)
        expect(provider.locator("html")).to_have_attribute("data-mode", theme)
        navigate(provider, "自分の対応待ち")
        provider.get_by_label("審査タスクの表示").select_option("actionable")
        card = provider.get_by_role("article", name="提供元宛ての担当問い合わせ", exact=True)
        target = card.get_by_role("link", name=title, exact=True)
        expect(target).to_be_visible()
        if width == 390:
            assert provider.evaluate("document.documentElement.scrollWidth") <= width
        expect(card.get_by_text(question, exact=True)).to_have_count(0)
        capture_scene(request.node, provider, 443, 0, "provider", target)
        capture_image(
            request.node,
            f"provider-inquiry/{width}-{theme}",
            provider,
            "provider-inquiry-assigned",
            "自分に割り当てられた同じ商品の問い合わせ",
        )
        target.press("Enter")
        detail = provider.get_by_role("region", name="提供元への問い合わせの詳細", exact=True)
        expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible()
        expect(detail.get_by_text(question, exact=True)).to_be_visible()
        detail.get_by_label("回答（必須）", exact=True).fill(answer)
        with provider.expect_response(
            lambda response: (
                urlsplit(response.url).path == f"{path}/{key}/reply" and response.request.method == "PUT"
            )
        ) as replied:
            detail.get_by_role("button", name="回答を送信", exact=True).press("Enter")
        assert replied.value.ok and replied.value.json()["inquiry_id"] == key

    page.reload()
    detail = page.get_by_role("region", name="提供元への問い合わせの詳細", exact=True)
    expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible(timeout=30_000)
    expect(detail.get_by_text(answer, exact=True)).to_be_visible()
    expect(detail.get_by_text("利用者確認待ち", exact=True)).to_be_visible()
    assert (
        api.get(f"{path}/{key}", headers=headers(api, "provider")).json()["status"] == "利用者確認待ち"
    )
    with page.expect_response(
        lambda response: (
            urlsplit(response.url).path == f"{path}/{key}/confirmation"
            and response.request.method == "PUT"
        )
    ) as confirmed:
        detail.get_by_role("button", name="回答を確認して完了", exact=True).press("Enter")
    assert confirmed.value.ok
    record = confirmed.value.json()
    assert record["inquiry_id"] == key and record["status"] == "完了"
    expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible()
    expect(detail.get_by_text("完了", exact=True)).to_be_visible()
    expect(detail.get_by_role("button", name="回答を確認して完了", exact=True)).to_have_count(0)
