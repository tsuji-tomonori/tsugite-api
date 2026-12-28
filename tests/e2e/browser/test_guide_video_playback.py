"""業務画面とガイドの手順から、役割ごとの動画を開閉して確認する。"""

import os
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.support.screenshots import capture_image
from tests.support.video.browser import verify_denied, verify_start
from tests.support.video.playback import CASES, playback_portal


def test_guide_video_playback(tmp_path: Path, request: pytest.FixtureRequest):
    """利用者・提供者・管理者が該当手順から字幕付きで再生でき、取得失敗時も入力と画面例を保つ。"""
    with playback_portal(tmp_path) as (url, data, state), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        for role, chapter, step, route in CASES:
            page = browser.new_page(viewport={"width": 390 if chapter == "04" else 1200, "height": 840})
            requests = []
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "request", lambda r: requests.append(r.url) if "/api/guide-videos" in r.url else None
            )
            page.goto(url)
            page.get_by_role("button", name=role, exact=True).click()
            expect(page.locator('[data-screen="home"]')).to_be_visible()
            page.goto(f"{url}/#/guide/{step.split('-')[0]}")
            trigger = page.locator(f'.guide-article [data-video-step="{step}"]')
            expect(trigger).to_be_visible()
            assert not requests
            trigger.press("Enter")
            movie = data["videos"][chapter]
            cue = next(c for c in data["cuts"][chapter] if c["id"] == step)
            start = movie["steps"][step]
            assert start > 0
            media = verify_start(page, chapter, start, cue["text"])
            assert all(data["commit"] in path and path.startswith(url + "/api/") for path in requests)
            if chapter == "04":
                verify_denied(page, data["commit"], data["run"])
            dialog = page.get_by_role("dialog", name="操作動画")
            assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth && d.offsetWidth <= innerWidth")
            page.get_by_label("再生速度").select_option("1.5")
            expect(media).to_have_js_property("playbackRate", 1.5)
            page.get_by_label("手順へ移動").select_option(index=0)
            expect(media).to_have_js_property("currentTime", 0)
            media.press("ArrowRight")
            expect(media).to_have_js_property("currentTime", 5)
            media.press("Space")
            page.wait_for_function(
                "() => document.querySelector('#guide-video-media').currentTime > 5.2"
            )
            media.press("Space")
            expect(media).to_have_js_property("paused", True)
            media.press("Escape")
            assert not errors, errors
            expect(dialog).to_be_hidden()
            expect(trigger).to_be_focused()
            assert page.locator("#guide-video-media").evaluate("m => !m.hasAttribute('src')")

            page.goto(f"{url}/#/{route}")
            expect(page.locator(f'[data-screen="{route}"]')).to_be_visible()
            if chapter == "04":
                page.locator("#search").fill("未送信の在庫検索")
            toggle = page.get_by_role("button", name="ナビゲーション", exact=True)
            if toggle.get_attribute("aria-expanded") == "false":
                toggle.click()
            quick = page.get_by_role("button", name="この画面の動画")
            quick.click()
            relevant = page.locator("#guide-video-titles")
            if (
                page.locator("#guide-video-choice").is_visible()
                or sum(1 for points in data["cuts"].values() if any(p["route"] == route for p in points))
                > 1
            ):
                target = relevant.locator("option").filter(has_text="第" + chapter + "編")
                expect(target).to_have_count(1)
                if relevant.is_visible():
                    relevant.select_option(label=target.inner_text())
            first = next(c for c in data["cuts"][chapter] if c["route"] == route)
            verify_start(page, chapter, movie["steps"][first["id"]], first["text"])
            dialog.get_by_role("button", name="閉じる").click()
            expect(quick).to_be_focused()
            if chapter == "04":
                expect(page.locator("#search")).to_have_value("未送信の在庫検索")
                page.goto(url + "/#/guide/apply")
                original = state["/portal/entry.json"]
                state["/portal/entry.json"] = b"{}"
                trigger.click()
                expect(dialog).to_contain_text("手順と画面例")
                expect(dialog.locator("video")).to_be_hidden()
                state["/portal/entry.json"] = original
                dialog.get_by_role("button", name="閉じる").click()
                expect(trigger).to_be_focused()
                expect(page.locator(".guide-article figure").first).to_be_visible()
                page.route("**/api/guide-videos/*", lambda item: item.abort())
                trigger.click()
                expect(dialog).to_contain_text("手順と画面例")
                expect(dialog.get_by_role("link", name="使い方ガイドを開く")).to_have_attribute(
                    "href", "#/guide"
                )
                capture_image(
                    request.node,
                    "guide",
                    page,
                    "video-fallback",
                    "動画が読めないときに文章と画面例を案内",
                )
            page.close()
        browser.close()
