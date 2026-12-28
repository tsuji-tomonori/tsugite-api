"""検証画面を撮影して保存する。"""

import json
import subprocess
from functools import cache
from hashlib import sha256
from urllib.parse import urlsplit
from weakref import WeakSet

import pytest
from playwright.sync_api import BrowserContext, Locator, Page

from tests.support.portal_server import ROOT
from tests.support.ui_scenes import CAPTURE_THEMES, CAPTURE_WIDTHS, scene_image
from tests.support.video import RECORDER

PRIVATE_CONTEXTS: WeakSet[BrowserContext] = WeakSet()
SENSITIVE = (
    'input[type="password"], input[autocomplete="one-time-code"], #login-code, '
    '.auth-qr, .auth-manual, .auth-key, [id^="credential-value-"]'
)


def capture_image(case: pytest.Item, mode: str, view: Page | Locator, name: str, caption: str) -> None:
    if RECORDER.get():
        return
    page = view if isinstance(view, Page) else view.page
    url = urlsplit(page.url)
    if page.context in PRIVATE_CONTEXTS or not (
        url.hostname == "127.0.0.1"
        or (mode == "reports" and url.scheme == "file")
        or (
            page.url == "about:blank"
            and mode in {"api-docs", "layout", "inputs", "light", "dark", "reports"}
        )
    ):
        return
    mask = [page.locator(SENSITIVE)]
    folder = ROOT / "artifacts" / "screenshots" / mode
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / (name + ".png")
    if isinstance(view, Page):
        view.screenshot(path=path, mask=mask, animations="disabled", full_page=True)
    else:
        view.screenshot(path=path, mask=mask, animations="disabled")
    case.user_properties.append(
        ("screenshot", path.relative_to(ROOT / "artifacts").as_posix() + "|" + caption)
    )


@cache
def source_sha() -> str:
    """撮影したチェックアウトのコミットを記録する。"""
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def capture_scene(
    case: pytest.Item, page: Page, issue: int, seconds: float, role: str, target: Locator
) -> None:
    """隔離ブラウザーの場面と撮影条件を同じJUnitケースに結び付ける。"""
    if recorder := RECORDER.get():
        recorder("scene", target, issue, seconds, role)
        return
    # 変異試験の一時コピーにはGitの版がないため、実画面の判定だけを残す。
    if not (ROOT / ".git").exists():
        return
    url = urlsplit(page.url)
    assert page.context not in PRIVATE_CONTEXTS and url.hostname == "127.0.0.1"
    assert page.viewport_size
    width = page.viewport_size["width"]
    theme = page.locator("html").get_attribute("data-mode")
    assert width in CAPTURE_WIDTHS.values() and theme in CAPTURE_THEMES
    name = scene_image(issue, seconds, role, width, theme)
    capture_image(case, "ui-scenes", page, name, f"#{issue} {seconds:g}秒・{role}・{width}px・{theme}")
    image = f"screenshots/ui-scenes/{name}.png"
    assert target.is_visible(), f"撮影する場面の操作対象が表示されません: #{issue} {seconds:g}秒"
    selected = target.element_handle()
    assert selected is not None
    original = selected.evaluate("(el) => el.getAttribute('style')")
    selected.evaluate(
        """(el) => {
            el.style.setProperty('outline', '3px solid #cf2638', 'important');
            el.style.setProperty('outline-offset', '2px', 'important');
        }"""
    )
    try:
        capture_image(
            case, "ui-scenes", page, name + "-highlight", f"#{issue} {seconds:g}秒・対象に赤枠"
        )
    finally:
        selected.evaluate(
            "(el, style) => style === null ? el.removeAttribute('style') : el.setAttribute('style', style)",
            original,
        )
    highlighted = f"screenshots/ui-scenes/{name}-highlight.png"
    metadata = {
        "issue": issue,
        "seconds": seconds,
        "role": role,
        "screen": url.fragment.partition("?")[0],
        "width": width,
        "theme": theme,
        "sha": source_sha(),
        "image": image,
        "image_sha256": sha256((ROOT / "artifacts" / image).read_bytes()).hexdigest(),
        "highlight": highlighted,
        "highlight_sha256": sha256((ROOT / "artifacts" / highlighted).read_bytes()).hexdigest(),
    }
    case.user_properties.append(("ui_scene", json.dumps(metadata, ensure_ascii=False, sort_keys=True)))


def capture_screen(case: pytest.Item, page: Page, role: str, phase: str, name: str) -> None:
    """合成データの業務画面と、撮影条件を同じ名前で保存する。"""
    if RECORDER.get():
        return
    if page.context in PRIVATE_CONTEXTS or urlsplit(page.url).hostname != "127.0.0.1":
        return
    width = (page.viewport_size or {})["width"]
    folder = ROOT / "artifacts/screenshots/journeys"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{role}-{name}-{phase}-{width}.jpg"
    page.screenshot(
        path=path,
        mask=[page.locator(SENSITIVE)],
        full_page=True,
        type="jpeg",
        quality=72,
        animations="disabled",
    )
    screen = urlsplit(page.url).fragment.partition("?")[0]
    metadata = {
        "role": role,
        "screen": screen,
        "phase": phase,
        "viewport": page.viewport_size,
        "sha": source_sha(),
        "test": case.nodeid,
        "image": path.name,
    }
    path.with_suffix(".json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    case.user_properties.append(
        (
            "screenshot",
            str(path.relative_to(ROOT / "artifacts")) + f"|{role}・{screen}・{phase}・{width}px",
        )
    )


def measure_home(case: pytest.Item, page: Page, role: str) -> None:
    """ログイン済みホームが操作可能になるまでをキャッシュ条件別に計測する。"""
    cdp = page.context.new_cdp_session(page)
    cdp.send("Network.enable")
    results = []
    for width in (390, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        cdp.send("Network.clearBrowserCache")
        for cache_state in ("cold", "warm"):
            page.reload()
            page.get_by_role("heading", name="ホーム", exact=True).wait_for(timeout=30000)
            page.wait_for_function(
                "document.querySelector('#app')?.getAttribute('aria-busy') !== 'true'"
            )
            duration = page.evaluate("performance.now()")
            assert duration > 0
            results.append({"width": width, "height": 900, "cache": cache_state, "ready_ms": duration})
    cdp.detach()
    output = ROOT / "artifacts/screenshots/journeys"
    output.mkdir(parents=True, exist_ok=True)
    data = {
        "role": role,
        "sha": source_sha(),
        "browser": "Chromium",
        "test": case.nodeid,
        "runs": results,
    }
    (output / f"home-timing-{role}.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )
