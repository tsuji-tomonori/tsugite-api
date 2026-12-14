"""利用者が通知から移行先を開き、承認後に新版へ切り替える。"""

import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

from tests.support.catalog import FORM, SPEC, approved, headers, invocation_headers, publish_asset
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


@pytest.mark.parametrize(
    ("width", "mode", "suffix"),
    [
        pytest.param(
            390, "light", "", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色表示")
        ),
        pytest.param(
            1440,
            "dark",
            "-desktop-dark",
            id="desktop-dark",
            marks=pytest.mark.case_detail("通常幅の暗色表示"),
        ),
    ],
)
def test_migrate_to_new_version(tmp_path, request, width, mode, suffix):
    """利用者は通知から新版に申請し、承認後は旧版の期限が来ても新版を利用できる。"""
    database = tmp_path / "versions.db"
    env = {
        **os.environ,
        "TSUGITE_DEMO": "1",
        "DATABASE_URL": "sqlite:///" + str(database),
    }
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        owner, user = headers(api, "provider"), headers(api, "consumer")
        old, old_url, legacy = approved(api, owner, user)
        new = (
            api.post(
                "/api/apis",
                headers=owner,
                json={
                    **FORM,
                    "name": "在庫・次期版",
                    "slug": "stock-v2",
                    "version_of": old,
                    "spec": {**SPEC, "info": {**SPEC["info"], "version": "2.0"}},
                },
            )
            .raise_for_status()
            .json()["id"]
        )
        publish_asset(api, "/api/apis/" + new, owner).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        provider, consumer = (
            browser.new_page(),
            browser.new_page(viewport={"width": width, "height": 844}),
        )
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
        expect(consumer.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        expect(consumer.locator("#app")).not_to_have_attribute("aria-busy", "true")
        consumer.get_by_label("表示モード").select_option(mode)
        expect(consumer.locator("html")).to_have_attribute("data-mode", mode)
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
        consumer.get_by_label("利用プロジェクト").select_option("finance")
        consumer.get_by_label("申請対象").select_option("project")
        consumer.locator("#environment").select_option("sandbox")
        auth = invocation_headers(api, user)
        next_version = f"/api/invoke/{old}~stock-v2/sandbox/finance/items"
        assert api.get(legacy, headers=auth).status_code == 200
        assert api.get(next_version, headers=auth).status_code == 403, "[migration-before-approval]"
        consumer.get_by_label("利用目的").fill("新しい在庫仕様への移行")
        consumer.get_by_role("button", name="申請する", exact=True).click()
        expect(
            consumer.get_by_role("row").filter(has_text="在庫・次期版").filter(has_text="承認待ち")
        ).to_contain_text("新しい在庫仕様への移行")
        capture_image(
            request.node,
            "versions",
            consumer,
            "migration-request" + suffix,
            "旧版の利用を継続しながら新版の利用を申請",
        )
        assert api.get(next_version, headers=auth).status_code == 403, "[migration-pending]"
        [pending] = (
            api.get("/api/requests", params={"asset_id": new}, headers=user).raise_for_status().json()
        )
        assert pending["status"] == "pending"
        api.post(
            "/api/requests/" + pending["id"],
            headers=owner,
            json={"action": "approve", "revision": pending["revision"], "reason": "新版の利用を確認"},
        ).raise_for_status()
        assert api.get(next_version, headers=auth).status_code == 200, "[migration-approved]"
        assert api.get(legacy, headers=auth).status_code == 200, "[migration-before-deadline]"

        # 隔離DBでは、送信済みの予約の日時だけを移して期限到達を再現する。
        # 製品の時間判定や承認経路は差し替えず、実際の時計待ちは発生させない。
        old_detail = api.get(old_url, headers=user).raise_for_status().json()
        windows = old_detail["retirements"]
        assert windows["sandbox"]["successor"] == new
        windows["sandbox"]["ends_at"] = (datetime.now(UTC) - timedelta(days=1)).isoformat()
        with closing(sqlite3.connect(database)) as db, db:
            changed = db.execute(
                "UPDATE assets SET retirements = ? WHERE id = ?",
                (json.dumps(windows), old),
            )
            assert changed.rowcount == 1
        retired = api.get(legacy, headers=auth)
        assert retired.status_code == 410, "[migration-old-after-deadline]"
        assert "旧版の提供は終了しました" in retired.text
        continued = api.get(next_version, headers=auth)
        assert continued.status_code == 200, "[migration-new-after-deadline]"
        with closing(sqlite3.connect(database)) as db:
            rows = db.execute(
                "SELECT request_id, asset_id, environment, status FROM invocation_logs "
                "WHERE request_id IN (?, ?)",
                (retired.headers["x-request-id"], continued.headers["x-request-id"]),
            ).fetchall()
        assert set(rows) == {
            (retired.headers["x-request-id"], old, "sandbox", 410),
            (continued.headers["x-request-id"], new, "sandbox", 200),
        }, "[migration-audit-version]"

        consumer.goto(url + "/#/api/" + old)
        expect(consumer.get_by_role("heading", name="在庫", exact=True)).to_be_visible()
        consumer.get_by_role("link", name="移行先の版を開く").press("Enter")
        expect(consumer).to_have_url(url + "/#/api/" + new)
        expect(consumer.get_by_role("heading", name="在庫・次期版", exact=True)).to_be_visible()
        expect(
            consumer.get_by_role("link", name="finance・共有・検証で試す", exact=True)
        ).to_have_attribute("href", "#/console/" + new + "?operation=&env=sandbox&project=finance")
        expect(consumer.get_by_text("判断理由　新版の利用を確認", exact=True)).to_be_visible()
        expect(consumer.get_by_text("在庫 · 2.0 · OpenAPI 3.0.3", exact=True)).to_be_visible()
        assert consumer.evaluate("document.documentElement.scrollWidth === innerWidth")
        capture_image(
            request.node,
            "versions",
            consumer,
            "migration-approved" + suffix,
            "旧版の提供終了後も承認済みの新版を利用できる",
        )
        browser.close()
