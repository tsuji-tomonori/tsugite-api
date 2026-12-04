"""検証画面を撮影して保存する。"""

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.support.portal_server import ROOT


def capture_image(case: pytest.Item, mode: str, view: Page | Locator, name: str, caption: str) -> None:
    folder = ROOT / "artifacts" / "screenshots" / mode
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / (name + ".png")
    view.screenshot(path=path, animations="disabled")
    case.user_properties.append(
        ("screenshot", path.relative_to(ROOT / "artifacts").as_posix() + "|" + caption)
    )


def guide_image(target: Locator, *steps: str) -> None:
    """架空データを使う業務画面で操作対象を表示し、手順に対応する原寸画像を保存する。"""
    page = target.page
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(target).to_be_visible()
    target.evaluate("el => el.scrollIntoView({block: 'nearest', behavior: 'instant'})")
    page.evaluate("document.fonts.ready")
    folder = ROOT / "artifacts/guide-screens"
    folder.mkdir(parents=True, exist_ok=True)
    image = page.screenshot(type="jpeg", quality=90, animations="disabled")
    for step in steps:
        (folder / f"{step}.jpg").write_bytes(image)
