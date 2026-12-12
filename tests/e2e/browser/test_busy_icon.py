"""待機中だけボタンの文字と同じ色のアイコンが表示されることを確認する。"""

import os

from playwright.sync_api import sync_playwright

from tests.support.portal_server import ROOT
from tests.support.screenshots import capture_image


def test_busy_icon_follows_button_color(request) -> None:
    """補助・主・危険操作を区別し、待機中だけ文字と同色のアイコンを表示する。"""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.set_content(
            '<button class="btn btn-view">検索</button><button class="btn btn-execute">保存</button>'
            '<button class="btn btn-danger">削除</button>'
        )
        page.add_style_tag(path=ROOT / "packages/frontend/public/ui.css")
        for mode, forced in (("light", "none"), ("dark", "none"), ("light", "active")):
            page.evaluate("mode => document.documentElement.style.colorScheme = mode", mode)
            page.emulate_media(forced_colors=forced)
            for name in ("検索", "保存", "削除"):
                button = page.get_by_role("button", name=name, exact=True)
                background = button.evaluate("el => getComputedStyle(el).backgroundColor")
                if forced == "none":
                    expected = {
                        "検索": ("rgb(255, 255, 255)", "rgb(27, 36, 53)"),
                        "保存": ("rgb(70, 85, 207)", "rgb(131, 155, 255)"),
                        "削除": ("rgb(255, 245, 244)", "rgb(65, 41, 47)"),
                    }
                    assert background == expected[name][mode == "dark"]
                    if name == "削除":
                        assert button.evaluate("el => getComputedStyle(el).borderStyle") == "double"
                button.evaluate("el => el.disabled = true")
                assert button.evaluate("el => getComputedStyle(el, '::after').content") == "none"
                button.evaluate("el => el.disabled = false")
                button.evaluate("el => el.setAttribute('aria-busy', 'true')")
                assert button.evaluate("el => getComputedStyle(el).backgroundColor") == background
                assert button.evaluate("""el => {
                    const icon = getComputedStyle(el, '::after');
                    return icon.content === '""' && icon.maskImage !== 'none'
                        && parseFloat(icon.width) > 0 && parseFloat(icon.height) > 0
                        && icon.backgroundColor === getComputedStyle(el).color;
                }""")
                if mode == "dark" and name == "保存":
                    capture_image(
                        request.node, mode, button, "busy-primary-dark", "ダーク配色で保存ボタンが待機中"
                    )
                button.evaluate("el => el.removeAttribute('aria-busy')")
                assert button.evaluate("el => getComputedStyle(el, '::after').content") == "none"
        browser.close()
