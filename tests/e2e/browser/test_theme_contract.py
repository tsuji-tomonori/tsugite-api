"""共通配色と操作状態を実際のブラウザーの描画で検証する。"""

import os
from pathlib import Path

import pytest
from playwright.sync_api import Locator, expect, sync_playwright

from tests.support.screenshots import capture_image

FRONTEND = Path("packages/frontend")
CONTROLS = """
<nav class="rail" aria-label="業務">
  <span class="brand-mark" aria-hidden="true"></span>
  <a href="#work">業務一覧</a>
  <button class="nav-item active" aria-current="page">現在の業務</button>
  <div class="rail-links"><a href="#work" aria-current="page">現在の業務の詳細</a></div>
</nav>
<main class="content" id="work">
  <h1>操作の確認</h1>
  <p class="subtitle">入力した情報を確認してください。</p>
  <label class="field" for="item"><span>対象名</span><input class="form-control" id="item" required></label>
  <div class="result-table"><table aria-label="対象一覧">
    <thead><tr><th scope="col">名称</th></tr></thead><tbody><tr><td>棚卸し結果</td></tr></tbody>
  </table></div>
  <div class="btn-grouping">
    <button class="btn btn-view" id="review">確認</button>
    <button class="btn btn-execute" id="commit">保存</button>
    <button class="btn btn-danger" id="remove">棚卸し結果を削除</button>
  </div>
</main>
"""


def contrast(target: Locator) -> float:
    """描画された前景と背景から文字コントラストを取る。"""
    return float(
        target.evaluate(
            r"""element => {
                const style = getComputedStyle(element);
                const luminance = color => color.match(/\d+/g).slice(0, 3)
                    .map(value => Number(value) / 255)
                    .map(value => value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4)
                    .reduce((sum, value, i) => sum + value * [.2126, .7152, .0722][i], 0);
                let backing = element;
                while (getComputedStyle(backing).backgroundColor === 'rgba(0, 0, 0, 0)') {
                    backing = backing.parentElement;
                }
                const a = luminance(style.color), b = luminance(getComputedStyle(backing).backgroundColor);
                return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
            }"""
        )
    )


def test_portal_palette_separates_operation_states_light(request: pytest.FixtureRequest) -> None:
    """明色で作業面・現在地・操作種別を区別し、文字コントラストを保つ。"""
    verify_palette(
        "light",
        (
            "255, 255, 255",
            "245, 247, 252",
            "27, 39, 65",
            "70, 85, 207",
            "233, 237, 255",
            "255, 245, 244",
        ),
        request,
    )


def test_portal_palette_separates_operation_states_dark(request: pytest.FixtureRequest) -> None:
    """暗色でも作業面・現在地・操作種別と操作順を維持し、文字コントラストを保つ。"""
    verify_palette(
        "dark",
        ("27, 36, 53", "21, 29, 44", "237, 241, 250", "131, 155, 255", "48, 60, 98", "65, 41, 47"),
        request,
    )


def verify_palette(
    mode: str, palette: tuple[str, str, str, str, str, str], request: pytest.FixtureRequest
) -> None:
    """同じ表示・操作の契約を一つの配色で検証し、その観測と画像を同じケースに残す。"""
    surface, rail, ink, primary, selected, danger = (f"rgb({color})" for color in palette)
    with (
        sync_playwright() as playwright,
        playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")) as browser,
    ):
        page = browser.new_page(viewport={"width": 390, "height": 844}, color_scheme=mode)
        page.set_content(CONTROLS)
        page.add_style_tag(path=FRONTEND / "public/ui.css")
        page.add_style_tag(path=FRONTEND / "src/web_app/components/list_layout.css")
        page.evaluate("mode => { document.documentElement.style.colorScheme = mode; }", mode)
        main = page.get_by_role("main")
        navigation = page.get_by_role("navigation", name="業務")
        current = navigation.get_by_role("button", name="現在の業務")
        mark = navigation.locator(".brand-mark")
        assert (
            mark.evaluate("""element => {
            const matrix = new DOMMatrixReadOnly(getComputedStyle(element).transform);
            return Math.round(Math.atan2(matrix.b, matrix.a) * 180 / Math.PI);
        }""")
            == -35
        ), "[brand-ring-angle] 現行の継手マークはマイナス35度の傾きを保つ"
        review, save, remove = (page.locator("#" + key) for key in ("review", "commit", "remove"))
        expect(main).to_have_css("background-color", surface)
        expect(navigation).to_have_css("background-color", rail)
        expect(navigation.get_by_role("link", name="業務一覧", exact=True)).to_have_css("color", ink)
        expect(current).to_have_css("background-color", selected)
        child = navigation.get_by_role("link", name="現在の業務の詳細")
        expect(child).to_have_css("background-color", selected)
        assert contrast(child) >= 4.5
        child.hover()
        hover_contrast = contrast(child)
        assert hover_contrast >= 4.5, (
            f"[current-child-hover-contrast] 選択済みリンクのホバー時のコントラスト: {hover_contrast:.3f}:1"
        )
        expect(child).to_have_css("text-decoration-line", "underline")
        page.mouse.move(0, 0)
        current.focus()
        page.keyboard.press("Tab")
        expect(child).to_be_focused()
        expect(child).to_have_css("outline-style", "solid")
        assert contrast(child) >= 4.5
        request.node.user_properties.append(
            ("finding", f"選択済みナビリンクのホバー時の文字コントラスト: {hover_contrast:.3f}:1")
        )
        expect(review).to_have_css("background-color", surface)
        assert save.evaluate("button => getComputedStyle(button).backgroundColor") == primary, (
            "[primary-palette] 主操作は選択した配色の青紫を使う"
        )
        expect(remove).to_have_css("background-color", danger)
        assert remove.evaluate("button => getComputedStyle(button).borderTopStyle") == "double", (
            "[danger-border] 危険操作は色だけでなく二重枠でも区別する"
        )
        expect(main.get_by_role("heading")).to_have_css("font-size", "27px")
        expect(main).to_have_css("font-size", "16px")
        expect(main.locator(".subtitle")).to_have_css("font-size", "14px")
        field = main.get_by_label("対象名")
        expect(field).to_have_css("min-height", "44px")
        expect(field).to_have_css("border-radius", "8px")
        expect(main.locator(".result-table")).to_have_css("border-radius", "12px")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for target in (
            main,
            navigation.get_by_role("link", name="業務一覧", exact=True),
            current,
            main.locator(".subtitle"),
            field,
        ):
            assert contrast(target) >= 4.5
        for target in (review, save, remove):
            expect(target).to_have_css("min-height", "44px")
            expect(target).to_have_css("border-radius", "8px")
            assert contrast(target) >= 4.5
            target.hover()
            assert contrast(target) >= 4.5
            page.mouse.down()
            assert contrast(target) >= 4.5
            page.mouse.up()
        page.mouse.move(0, 0)
        save.focus()
        page.keyboard.press("Tab")
        expect(remove).to_be_focused()
        expect(remove).to_have_css("outline-style", "solid")
        save.evaluate("button => { button.disabled = true; }")
        expect(save).to_be_disabled()
        expect(save).to_have_css("cursor", "not-allowed")
        assert contrast(save) >= 4.5
        assert save.evaluate("button => getComputedStyle(button, '::after').content") == "none"
        save.evaluate("button => button.setAttribute('aria-busy', 'true')")
        expect(save).to_have_css("cursor", "progress")
        expect(save).to_have_css("background-color", primary)
        assert save.evaluate("""button => {
            const icon = getComputedStyle(button, '::after');
            return icon.maskImage !== 'none' && icon.backgroundColor === getComputedStyle(button).color;
        }""")
        capture_image(
            request.node, mode, main, f"theme-contract-{mode}", "合成部品で補助・危険・処理中を比較"
        )
        page.emulate_media(forced_colors="active")
        expect(remove).to_have_css("border-top-style", "double")
        expect(remove).to_have_css("outline-style", "solid")
