"""利用者が通知から移行先を開き、別の版に利用申請する。"""

import os
from datetime import UTC, datetime, timedelta

import httpx
from playwright.sync_api import expect, sync_playwright

from tests.support.catalog import FORM, approved, headers, publish_asset
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


def test_migrate_to_new_version(tmp_path, request):
    """提供者が旧版の終了を予約し、利用者が通知から新版の利用を申請できる。"""
    env = {
        **os.environ,
        "TSUGITE_DEMO": "1",
        "DATABASE_URL": "sqlite:///" + str(tmp_path / "versions.db"),
    }
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        owner, user = headers(api, "provider"), headers(api, "consumer")
        old, _, _ = approved(api, owner, user)
        new = (
            api.post(
                "/api/apis",
                headers=owner,
                json={**FORM, "name": "在庫・次期版", "slug": "stock-v2", "version_of": old},
            )
            .raise_for_status()
            .json()["id"]
        )
        publish_asset(api, "/api/apis/" + new, owner).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        provider, consumer = browser.new_page(), browser.new_page(viewport={"width": 390, "height": 844})
        provider.goto(url)
        provider.get_by_role("button", name="提供チーム", exact=True).click()
        expect(provider.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        expect(provider.locator("#app")).not_to_have_attribute("aria-busy", "true")
        provider.goto(url + "/#/api/" + old)
        expect(provider.locator("#app")).not_to_have_attribute("aria-busy", "true")
        provider.get_by_role("link", name="旧版の提供終了を予約").press("Enter")
        expect(provider).to_have_url(url + "/#/version-retirement/" + old)
        provider.get_by_label("終了する環境").select_option("sandbox")
        provider.get_by_label("移行先のAPI識別名").fill("stock-v2")
        provider.get_by_label("終了日時").fill((datetime.now(UTC) + timedelta(days=1)).isoformat())
        provider.once("dialog", lambda dialog: dialog.accept())
        provider.get_by_role("button", name="提供終了を予約").click()
        expect(provider.get_by_role("heading", name="検証の提供終了予定")).to_be_visible()
        consumer.goto(url)
        consumer.get_by_role("button", name="利用チーム", exact=True).click()
        expect(consumer.get_by_role("button", name="ナビゲーション")).to_be_visible()
        expect(consumer.locator("#app")).not_to_have_attribute("aria-busy", "true")
        consumer.goto(url + "/#/notifications")
        row = consumer.get_by_role("row").filter(has_text="の版移行")
        expect(consumer.locator("#app")).not_to_have_attribute("aria-busy", "true")
        product_link = row.get_by_role("link", name="関連するAPIを開く")
        expect(product_link).to_have_attribute("href", "#/api/" + old)
        product_link.press("Enter")
        expect(consumer).to_have_url(url + "/#/api/" + old)
        consumer.get_by_role("link", name="移行先の版を開く").click()
        expect(consumer.get_by_role("heading", name="在庫・次期版", exact=True)).to_be_visible()
        consumer.get_by_role("link", name="利用申請へ進む").click()
        consumer.get_by_label("利用目的").fill("新しい在庫仕様への移行")
        consumer.get_by_role("button", name="申請する", exact=True).click()
        expect(
            consumer.get_by_role("row").filter(has_text="在庫・次期版").filter(has_text="承認待ち")
        ).to_contain_text("新しい在庫仕様への移行")
        capture_image(
            request.node,
            "versions",
            consumer,
            "migration-request",
            "旧版の利用を継続しながら新版の利用を申請",
        )
        browser.close()
