"""役割と検索語で使い方を絞り込み、記事から対象画面を開く操作と読み取り専用の部品プレビューを検証する。"""

import os
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


def test_usage_guide(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """役割と検索語で使い方を絞り込み、手順から対象画面を開ける"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "guide.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        tasks = (
            ("利用チーム", "利用者", "夜間バッチから呼びたい", "credential", "APIキー"),
            ("提供チーム", "提供者", "読み取りだけ許可したい", "operations", "提供するAPI"),
            ("管理者", "管理者", "新入社員を招待したい", "member", "ユーザー管理"),
        )
        for persona, role, query, article, target in tasks:
            page = browser.new_page(viewport={"width": 390 if role == "利用者" else 1200, "height": 850})
            page.goto(url)
            page.get_by_role("button", name=persona, exact=True).click()
            page.locator(".guide-shortcut").click()
            start = page.locator(".guide-start section").filter(
                has=page.get_by_role("heading", name=role, exact=True)
            )
            start.get_by_role("link").first.click()
            onward = page.get_by_role("link", name="次の手順へ", exact=False)
            onward.click()
            expect(page.get_by_text("2/", exact=False).first).to_be_visible()
            page.get_by_role("link", name="使い方ガイドの一覧に戻る").click()
            page.locator("summary").filter(has_text="検索条件").click()
            user_input = page.get_by_role("searchbox", name="何をしたいですか？")
            user_input.fill(query)
            page.get_by_label("業務の種類", exact=True).select_option(role)
            first = page.locator("#guide-grid tr:visible a").first
            expect(first).to_have_attribute("href", "#/guide/" + article)
            first.click()
            preview = page.locator(".guide-preview")
            steps = page.locator(".guide-article > ol > li")
            expect(steps.first).to_be_visible()
            assert steps.count() > 1 and steps.count() == preview.count()
            for step in steps.all():
                sample = step.locator("figure .guide-preview")
                assert sample.evaluate("el => el.inert")
                for target_node in sample.locator("[data-guide-target]").all():
                    expect(target_node).to_be_visible()
                    expect(target_node).to_have_css("outline-style", "solid")
            control = preview.locator("input:not([type=hidden]), select").first
            control.evaluate("el => el.focus()")
            expect(control).not_to_be_focused()
            if role == "管理者":
                email = preview.locator("[data-guide-target='#member-email']")
                email.click(force=True)
                page.keyboard.type("sample")
                expect(email).to_have_value("")
                pressed = preview.locator("button").first
                pressed.evaluate("el => el.addEventListener('click', () => el.dataset.clicked = 'yes')")
                pressed.click(force=True)
                expect(pressed).not_to_have_attribute("data-clicked", "yes")
                theme = page.get_by_role("combobox", name="表示モード")
                theme.select_option("light")
                light = email.evaluate("el => getComputedStyle(el).backgroundColor")
                theme.select_option("dark")
                assert email.evaluate("el => getComputedStyle(el).backgroundColor") != light
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            capture_image(request.node, "guide", page, article, role + "が検索して開いた手順")
            page.go_back()
            page.locator("summary").filter(has_text="検索条件").click()
            expect(user_input).to_have_value(query)
            user_input.fill("unmatchedXYZ")
            expect(page.locator("#guide-empty")).to_be_visible()
            page.get_by_role("button", name="条件をクリア").click()
            expect(user_input).to_be_focused()
            cards = page.locator("#guide-grid tr:visible a")
            expect(cards).to_have_count(20)
            if role == "利用者":
                page.locator('#guide-grid [href="#/guide/member"]').click()
                expect(page.get_by_role("button", name="「ユーザー管理」を開く")).to_have_count(0)
                page.get_by_role("link", name="使い方ガイドの一覧に戻る").click()
            page.locator(f'#guide-grid [href="#/guide/{article}"]').click()
            page.get_by_role("button", name=f"「{target}」を開く").click()
            expect(page.get_by_role("heading", name=target, exact=True).first).to_be_visible()
            page.close()
        browser.close()
