"""長い商品名・操作・必須ラベルを文字拡大時の実画面で確認する。"""

import re

import pytest
from playwright.sync_api import Locator, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, SPEC, headers

__all__ = ["portal_session"]

NAME = "共同配送の棚卸し情報" + "WarehouseInventoryTracking2026" * 3 + "最終版"
PATH = "/inventory/" + "WarehouseStatusHistory" * 4
EXAMPLE = "StockReconciliationSampleValue" * 5
LABEL = "照合に使う社内番号" + "WarehouseReconciliationId" * 3 + "末尾まで"


def assert_wrapped(target: Locator, message: str) -> None:
    """全文字の描画が要素内に収まり、複数行に折り返されることを確認する。"""
    layout = target.evaluate(
        """element => {
            const range = document.createRange();
            range.selectNodeContents(element);
            const rect = element.getBoundingClientRect();
            const left = Math.max(0, rect.left);
            const right = Math.min(innerWidth, rect.right);
            const fragments = [...range.getClientRects()].filter(item => item.width > 0);
            return {
                lines: new Set(fragments.map(item => Math.round(item.top))).size,
                contained: fragments.every(item => item.left >= left - 1 && item.right <= right + 1),
            };
        }"""
    )
    assert layout["lines"] >= 2 and layout["contained"], f"{message} 描画行と左右端: {layout}"


@pytest.mark.parametrize(
    ("mode", "width"),
    [
        pytest.param(
            "light",
            1440,
            id="desktop-light",
            marks=pytest.mark.case_detail("通常幅の明色表示で文字を二倍にする"),
        ),
        pytest.param(
            "dark",
            1440,
            id="desktop-dark",
            marks=pytest.mark.case_detail("通常幅の暗色表示で文字を二倍にする"),
        ),
        pytest.param(
            "light",
            390,
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色表示で文字を二倍にする"),
        ),
        pytest.param(
            "dark",
            390,
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色表示で文字を二倍にする"),
        ),
    ],
)
def test_long_product_labels_with_enlarged_text(
    portal_session: PortalSession, mode: str, width: int
) -> None:
    """文字を2倍にしても長い商品名・仕様・必須ラベルを末尾まで読める。"""
    api, page, capture = portal_session
    _, product = publish(
        api,
        headers(api, "provider"),
        {
            **FORM,
            "name": NAME,
            "slug": "long-labels-inventory-test",
            "offers": {"sandbox": {"route": "provider", "fields": [{"label": LABEL, "required": True}]}},
            "spec": {
                **SPEC,
                "paths": {
                    PATH: {
                        "get": {
                            **SPEC["paths"]["/items"]["get"],
                            "parameters": [
                                {
                                    "in": "query",
                                    "name": "stock_code",
                                    "required": True,
                                    "schema": {"type": "string"},
                                    "example": EXAMPLE,
                                }
                            ],
                        },
                    },
                },
            },
        },
    )
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    page.evaluate(
        """() => {
            const root = document.documentElement;
            root.style.fontSize = (2 * parseFloat(getComputedStyle(root).fontSize)) + 'px';
        }"""
    )
    page.evaluate("path => { location.hash = path; }", "/api/" + product["id"])
    heading = page.get_by_role("heading", name=NAME, level=1, exact=True)
    expect(heading).to_be_visible()
    expect(heading).to_have_css("font-size", "54px")
    assert_wrapped(heading, "[long-product-name-fits]")
    operation = page.locator(".doc-operation > summary").filter(has_text=re.compile(re.escape(PATH)))
    expect(operation).to_have_text("GET " + PATH)
    assert_wrapped(operation.locator("span").last, "[long-operation-path-fits]")
    sample = page.locator(".operation-definition code").filter(has_text=EXAMPLE)
    expect(sample).to_have_text(EXAMPLE)
    assert "monospace" in sample.evaluate("(code) => getComputedStyle(code).fontFamily")
    assert_wrapped(sample, "[long-spec-example-fits]")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(heading, "enlarged-product-name", "文字200%でも長い日本語・英数のAPI名を末尾まで表示する")
    capture(operation, "enlarged-operation-path", "文字200%で空白のないAPIパスが折り返される")
    capture(sample.locator(".."), "enlarged-spec-example", "文字200%で等幅表示の入力例が折り返される")

    page.get_by_role("link", name="利用申請へ進む", exact=True).press("Enter")
    expect(page.get_by_role("heading", name="利用申請", exact=True)).to_be_visible()
    field = page.get_by_role("textbox", name=LABEL + "（必須）", exact=True)
    expect(field).to_have_js_property("required", True)
    assert field.get_attribute("id") == "answer-sandbox-0"
    label = page.locator("#answer-sandbox-0-label")
    expect(label).to_have_text(LABEL + "（必須）")
    expect(label).to_have_css("font-size", "32px")
    assert_wrapped(label, "[long-required-label-fits]")
    color = "rgb(180, 35, 24)" if mode == "light" else "rgb(255, 146, 138)"
    mark = label.evaluate(
        """label => {
            const mark = getComputedStyle(label, '::before');
            return [mark.content.split(' / ')[0], mark.display, mark.visibility, mark.color];
        }"""
    )
    assert mark[0] == '"*"' and mark[1] != "none" and mark[2:] == ["visible", color], (
        f"[long-required-label-marker] 必須記号の表示と色: {mark}"
    )
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(label, "enlarged-required-label", "提供者が設定した長いラベルと必須記号を同時に読む")
