"""商品説明のMarkdownとHTMLの文字表示を登録から再編集まで確認する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def _expect_description(description: Locator) -> None:
    expect(description.get_by_role("heading", level=2, name="商品説明の確認")).to_be_visible()
    expect(description.locator("strong")).to_have_text("Markdownの強調")
    expect(description.locator("em"), "[product-description-keeps-literal-tag]").to_have_count(0)
    expect(description).to_contain_text("<em>タグを含めて説明する</em>")
    expect(description.get_by_role("listitem")).to_have_text(["倉庫を選ぶ", "在庫数を確認する"])
    table = description.get_by_role("table")
    expect(table, "[product-description-semantic-table]").to_be_visible()
    expect(table.get_by_role("columnheader")).to_have_text(["項目", "値"])
    expect(table.get_by_role("cell")).to_have_text(["実在庫", "12個"])


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で説明の表・リスト・タグ文字を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で説明の表・リスト・タグ文字を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で説明の表・リスト・タグ文字を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅の暗色で説明の表・リスト・タグ文字を確認する。"),
        ),
    ],
)
def test_product_description_literal_tag_round_trip(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """1,000文字の説明で、プレビュー・保存後・再編集に表・リスト・タグ文字を残す。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "提供するAPI")
    page.get_by_role("button", name="APIを登録", exact=True).click()
    page.locator("#name").fill("商品説明確認API")
    page.locator("#api-slug").fill("description-example")
    page.get_by_role("button", name="商品説明へ", exact=True).press("Enter")
    field = page.get_by_role("textbox", name="用途・説明", exact=True)
    synopsis = (
        "## 商品説明の確認\n\n"
        "- 倉庫を選ぶ\n- 在庫数を確認する\n\n"
        "| 項目 | 値 |\n| --- | --- |\n| 実在庫 | 12個 |\n\n"
        "この例では <em>タグを含めて説明する</em> と **Markdownの強調** を区別します。\n\n"
    )
    source = synopsis + "在庫照会の説明です。" * 100
    source = source[:1000]
    assert len(source) == 1000
    field.fill(source)
    expect(page.get_by_text("説明のプレビュー", exact=True)).to_be_visible()
    preview = page.locator(".description-preview")
    expect(preview.get_by_text("1000 / 1,000文字", exact=True)).to_be_visible()
    _expect_description(preview.locator(".product-description"))
    capture(page, "description-literal-before", "保存前の文字数とタグの文字表示")

    page.get_by_role("button", name="接続先と仕様へ", exact=True).press("Enter")
    page.locator("#sandbox").select_option("sample-sandbox")
    page.get_by_role("button", name="下書きを保存", exact=True).click()
    edit = page.get_by_role("button", name="内容を編集", exact=True)
    expect(edit).to_be_visible()
    page.reload()
    _expect_description(page.locator(".product-description"))
    capture(page, "description-literal-saved", "保存後のMarkdown表示とタグの文字表示")
    edit.click()
    expect(field).to_have_value(source)
    preview = page.locator(".description-preview")
    if not preview.get_by_text("1000 / 1,000文字", exact=True).is_visible():
        page.get_by_text("説明のプレビュー", exact=True).click()
    expect(preview.get_by_text("1000 / 1,000文字", exact=True)).to_be_visible()
    _expect_description(preview.locator(".product-description"))
    capture(page, "description-literal-edit", "再編集で元のタグ文字とプレビューを保つ")

    writes: list[str] = []
    previews: list[str] = []
    page.on(
        "request",
        lambda outgoing: (
            writes.append(outgoing.url)
            if outgoing.method == "PUT" and urlsplit(outgoing.url).path.startswith("/api/apis/")
            else None
        ),
    )
    page.on(
        "request",
        lambda outgoing: (
            previews.append(outgoing.url)
            if outgoing.method == "POST" and urlsplit(outgoing.url).path.endswith("/change-preview")
            else None
        ),
    )
    field.fill(source + "。")
    expect(preview.get_by_text("1001 / 1,000文字", exact=True)).to_be_visible()
    save = page.get_by_role("button", name="変更を保存", exact=True)
    save.click()
    expect(page.locator("#summary-error"), "[product-description-blocks-before-save]").to_contain_text(
        "1,000文字以内で入力してください。"
    )
    expect(field).to_have_attribute("aria-invalid", "true")
    expect(field).to_have_value(source + "。")
    assert previews == [] and writes == [], "[product-description-blocks-before-save]"
    capture(page, "description-literal-too-long", "1,001文字を保持し、説明欄に上限を案内")
    corrected = source[:-1] + "。"
    field.fill(corrected)
    save.click()
    expect(edit).to_be_visible()
    assert len(writes) == 1
    page.reload()
    edit.click()
    expect(field).to_have_value(corrected)
