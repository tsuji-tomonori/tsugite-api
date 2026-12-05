"""検証画面を撮影して保存する。"""

import json
import os
import subprocess
from functools import cache
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Page

from tests.support.portal_server import ROOT


def capture_image(case: pytest.Item, mode: str, view: Page | Locator, name: str, caption: str) -> None:
    folder = ROOT / "artifacts" / "screenshots" / mode
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / (name + ".png")
    if isinstance(view, Page):
        view.screenshot(path=path, animations="disabled", full_page=True)
    else:
        view.screenshot(path=path, animations="disabled")
    case.user_properties.append(
        ("screenshot", path.relative_to(ROOT / "artifacts").as_posix() + "|" + caption)
    )


@cache
def source_sha() -> str:
    """撮影したチェックアウトのコミットを記録する。"""
    return (
        os.environ.get("GITHUB_SHA")
        or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    )


def capture_screen(case: pytest.Item, page: Page, role: str, phase: str, name: str) -> None:
    """合成データの業務画面と、撮影条件を同じ名前で保存する。"""
    width = (page.viewport_size or {})["width"]
    folder = ROOT / "artifacts/screenshots/journeys"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{role}-{name}-{phase}-{width}.jpg"
    page.screenshot(path=path, full_page=True, type="jpeg", quality=72, animations="disabled")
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
