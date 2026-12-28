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
from tests.support.catalog_journey import approve_in_browser, choose_view
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES
from tests.support.video import detail as video_detail


def test_migrate_to_new_version(tmp_path, request):
    """利用者は通知から新版に申請し、390pxの明色表示で期限後も承認済みの新版を利用できる。"""
    migrate_to_new_version(tmp_path, request, width=390, mode="light", suffix="")


def test_migrate_to_new_version_desktop_dark(tmp_path, request):
    """利用者は通常幅の暗色表示で新版へ移行し、確定した版ごとの結果を確認できる。"""
    migrate_to_new_version(tmp_path, request, width=1440, mode="dark", suffix="-desktop-dark")


def test_migrate_to_new_version_mobile_dark(tmp_path, request):
    """利用者は390pxの暗色表示で旧版の通知から新版への移行を完了できる。"""
    migrate_to_new_version(tmp_path, request, width=390, mode="dark", suffix="-mobile-dark")


def test_migrate_to_new_version_desktop_light(tmp_path, request):
    """利用者は通常幅の明色表示で旧版の通知から新版への移行を完了できる。"""
    migrate_to_new_version(tmp_path, request, width=1440, mode="light", suffix="-desktop-light")


VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で提供者が説明を更新し旧版の移行先を予約する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で提供者が説明を更新し旧版の移行先を予約する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で提供者が説明を更新し旧版の移行先を予約する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で提供者が説明を更新し旧版の移行先を予約する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で提供者が説明を更新し旧版の移行先を予約する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で提供者が説明を更新し旧版の移行先を予約する。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_provider_edits_description_and_schedules_successor(tmp_path, request, width, theme):
    """提供者が説明だけを編集し、既存の利用権を保ったまま同じ商品の新版へ案内する。"""
    migrate_to_new_version(
        tmp_path, request, width=width, mode=theme, suffix=f"-scene-{width}-{theme}", scene_only=True
    )


def migrate_to_new_version(tmp_path, request, *, width, mode, suffix, scene_only=False):
    """隔離データで利用申請から旧版の終了までを操作し、条件ごとの画像を採取する。"""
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
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        provider, consumer = (
            browser.new_page(viewport={"width": width, "height": 844}),
            browser.new_page(viewport={"width": width, "height": 844}),
        )
        provider.goto(url)
        provider.get_by_role("button", name="提供チーム", exact=True).click()
        expect(provider.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        expect(provider.locator("#app")).not_to_have_attribute("aria-busy", "true")
        if scene_only:
            provider.get_by_label("表示モード").select_option(mode)
            expect(provider.locator("html")).to_have_attribute("data-mode", mode)
        provider.goto(url + "/#/api/" + old)
        expect(provider.locator("#app")).not_to_have_attribute("aria-busy", "true")
        auth = invocation_headers(api, user)
        assert api.get(legacy, headers=auth).status_code == 200
        old_before = api.get(old_url, headers=owner).raise_for_status().json()
        grants_before = (
            api.get("/api/requests", params={"asset_id": old}, headers=user).raise_for_status().json()
        )
        assert any(
            row["status"] == "approved" and row["environment"] == "sandbox" for row in grants_before
        )
        provider.get_by_role("button", name="内容を編集", exact=True).click()
        summary = provider.locator("#summary")
        summary.fill("旧版の説明だけを更新します")
        if scene_only:
            expect(summary).to_have_value("旧版の説明だけを更新します")
            if width == 390:
                assert provider.evaluate("document.documentElement.scrollWidth <= innerWidth")
            capture_scene(request.node, provider, 447, 0, "provider", summary)
            capture_image(
                request.node,
                f"version-scenes/{width}-{mode}",
                provider,
                "provider-edits-description",
                "提供者が旧版の説明だけを変更",
            )
        provider.get_by_role("button", name="変更を保存", exact=True).click()
        expect(provider.get_by_text("掲載内容を保存しました", exact=True)).to_be_visible()
        old_after = api.get(old_url, headers=owner).raise_for_status().json()
        assert old_after["summary"] == "旧版の説明だけを更新します"
        assert old_after["published"] and old_after["spec"] == old_before["spec"]
        assert (
            api.get("/api/requests", params={"asset_id": old}, headers=user).raise_for_status().json()
            == grants_before
        )
        assert api.get(legacy, headers=auth).status_code == 200, "[migration-text-only-keeps-grant]"
        provider.get_by_label("表示モード").select_option(mode)
        expect(provider.locator("html")).to_have_attribute("data-mode", mode)
        provider.get_by_role("link", name="同じ商品の新版を登録", exact=True).click()
        expect(provider).to_have_url(url + "/#/register?version_of=" + old)
        expect(
            provider.get_by_text("新版は公開後に個別の利用申請が必要です。", exact=False)
        ).to_be_visible()
        provider.get_by_label("API名", exact=True).fill("在庫・次期版")
        provider.locator("#api-slug").fill("stock-v2")
        provider.get_by_role("button", name="商品説明へ", exact=True).press("Enter")
        provider.locator("#summary").fill("新しい仕様で在庫を確認する")
        provider.get_by_role("button", name="接続先と仕様へ", exact=True).press("Enter")
        provider.locator("#spec").fill(json.dumps({**SPEC, "info": {**SPEC["info"], "version": "2.0"}}))
        provider.locator("#sandbox").select_option(FORM["targets"]["sandbox"])
        provider.get_by_role("button", name="下書きを保存", exact=True).click()
        expect(provider.get_by_role("button", name="公開申請する", exact=True)).to_be_visible()
        new = provider.url.rsplit("/", 1)[-1]
        new_url = "/api/apis/" + new
        draft = api.get(new_url, headers=owner).raise_for_status().json()
        assert draft["id"] != old and draft["version_root"] == old and not draft["published"]
        provider.get_by_role("button", name="公開申請する", exact=True).click()
        expect(provider.get_by_role("button", name="公開申請を取り下げる")).to_be_visible()
        pending_publication = api.get(new_url, headers=owner).raise_for_status().json()
        assert pending_publication["publication_stage"] and not pending_publication["published"]
        capture_image(
            request.node,
            "versions",
            provider,
            "successor-publication-pending" + suffix,
            "独立した新版の公開申請は承認待ち",
        )
        approve_in_browser(browser, provider, url, "在庫・次期版")
        expect(provider.get_by_role("button", name="掲載を取り下げる")).to_be_visible()
        assert api.get(new_url, headers=owner).raise_for_status().json()["published"]
        assert api.get(legacy, headers=auth).status_code == 200
        capture_image(
            request.node,
            "versions",
            provider,
            "successor-publication-approved" + suffix,
            "独立した承認で新版を公開しても旧版は引き続き利用可能",
        )
        provider.goto(url + "/#/api/" + old)
        expect(provider.get_by_role("heading", name="在庫", exact=True)).to_be_visible()
        provider.get_by_role("link", name="旧版の提供終了を予約").press("Enter")
        expect(provider).to_have_url(url + "/#/version-retirement/" + old)
        provider.get_by_label("終了する環境").select_option("sandbox")
        successor = provider.get_by_label("移行先のAPI識別名")
        successor.fill("stock-v2")
        target = provider.locator("#retirement-choice-sandbox")
        expect(target).to_have_attribute("aria-pressed", "true")
        if provider.locator("#retirement-choice-production").count():
            provider.locator("#retirement-choice-production").press("Enter")
            expect(provider.get_by_label("終了する環境")).to_have_value("production")
            target.press("Enter")
            expect(provider.get_by_label("終了する環境")).to_have_value("sandbox")
            expect(successor, "[version-selection-draft]").to_have_value("stock-v2")
        deadline = (datetime.now(UTC) + timedelta(days=1)).isoformat()
        provider.get_by_label("終了日時").fill(deadline)
        if scene_only:
            expect(successor).to_have_value("stock-v2")
            expect(provider.get_by_label("終了する環境")).to_have_value("sandbox")
            expect(provider.get_by_label("終了日時")).to_have_value(deadline)
            capture_scene(request.node, provider, 447, 14, "provider", successor)
            capture_image(
                request.node,
                f"version-scenes/{width}-{mode}",
                provider,
                "provider-schedules-successor",
                "選択した検証環境、移行先の新版と終了日時",
            )
        provider.once("dialog", lambda dialog: dialog.accept())
        provider.get_by_role("button", name="提供終了を予約").click()
        expect(provider.get_by_role("heading", name="検証の提供終了予定")).to_be_visible()
        ends_at = (
            api.get(old_url, headers=owner)
            .raise_for_status()
            .json()["retirements"]["sandbox"]["ends_at"]
        )
        expect(provider.get_by_text("旧版の終了日時　" + ends_at, exact=True)).to_be_visible()
        expect(provider.get_by_role("link", name="移行先の版を開く")).to_have_attribute(
            "href", "#/api/" + new
        )
        if scene_only:
            assert datetime.fromisoformat(ends_at) == datetime.fromisoformat(deadline)
            saved = api.get(old_url, headers=owner).raise_for_status().json()
            assert saved["published"] and set(saved["retirements"]) == {"sandbox"}
            assert api.get(legacy, headers=auth).status_code == 200
            status = provider.get_by_role("region", name="版・環境別の提供状況")
            expect(status.get_by_text("現在有効な利用権レコード：1件", exact=True)).to_have_count(1)
            expect(status.get_by_text("申請受付：対象の掲載あり", exact=True).first).to_be_visible()
            with closing(sqlite3.connect(database)) as db:
                notice = db.execute(
                    "SELECT count(*) FROM notices WHERE asset_id = ? AND project = ? AND title LIKE ?",
                    (old, "finance", "%の版移行"),
                ).fetchone()
            assert notice == (1,)
            expect(provider.get_by_text("旧版の提供終了を予約しました", exact=True)).to_be_visible()
            capture_scene(request.node, provider, 447, 18, "provider", status)
        unlist = provider.get_by_role("button", name="掲載を取り下げる", exact=True)
        video_detail("close-intake", unlist)
        with provider.expect_event("dialog") as removal:
            provider.once("dialog", lambda dialog: dialog.accept())
            unlist.click()
        assert "新しい利用申請の受付を止めます" in removal.value.message
        assert "既存の利用権は継続します" in removal.value.message
        expect(provider.get_by_role("button", name="公開申請する", exact=True)).to_be_visible()
        assert not api.get(old_url, headers=owner).raise_for_status().json()["published"]
        stopped = api.post(
            old_url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "production", "reason": "別環境の利用を申請"},
        )
        assert stopped.status_code == 409
        assert stopped.json()["detail"] == "対象のAPIまたは環境は申請できません"
        assert api.get(legacy, headers=auth).status_code == 200, (
            "[migration-unlisted-keeps-existing-grant]"
        )
        if scene_only:
            status = provider.get_by_role("region", name="版・環境別の提供状況")
            expect(status.get_by_text("申請受付：受付終了", exact=True).first).to_be_visible()
            expect(status.get_by_text("現在有効な利用権レコード：1件", exact=True)).to_have_count(1)
            same_env = api.post(
                old_url + "/requests",
                headers=user,
                json={
                    "project": "finance",
                    "environment": "sandbox",
                    "reason": "同じ環境の個人利用を申請",
                    "personal": True,
                },
            )
            assert same_env.status_code == 409
            assert same_env.json()["detail"] == "対象のAPIまたは環境は申請できません"
            capture_scene(request.node, provider, 447, 22, "provider", status)
        capture_image(
            request.node,
            "versions",
            provider,
            "legacy-intake-closed" + suffix,
            "既存の利用を継続する間も旧版は再掲載まで新規申請を受け付けない",
        )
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
        choose_view(consumer, "grant-kind", "project")
        consumer.locator("#environment").select_option("sandbox")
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

        if scene_only:
            unrelated = (
                api.post(
                    "/api/apis",
                    headers=owner,
                    json={**FORM, "slug": "unrelated-ch13", "name": "別の商品"},
                )
                .raise_for_status()
                .json()["id"]
            )
            unrelated_url = "/api/apis/" + unrelated
            unrelated_before = api.get(unrelated_url, headers=owner).raise_for_status().json()
            # PyScriptの起動と同じ商品の再取得を終えてから、業務表示の5秒を計る。
            with provider.expect_response(
                lambda response: response.request.method == "GET" and response.url == url + old_url
            ) as refreshed:
                provider.reload()
            assert refreshed.value.ok and refreshed.value.json()["id"] == old
            expect(provider.locator("#app")).not_to_have_attribute("aria-busy", "true", timeout=30000)
            status = provider.get_by_role("region", name="版・環境別の提供状況")
            expect(status.get_by_text("旧版の提供期間：終了", exact=True)).to_be_visible()
            expect(status.get_by_text("指定の後継版：公開・提供確認済み", exact=True)).to_be_visible()
            closed = api.get(old_url, headers=owner).raise_for_status().json()["provider_version_status"]
            assert closed["sandbox"]["effective_records"] == 0 and closed["sandbox"]["successor"] == new
            assert not closed["production"]["deadline_reached"]
            capture_scene(request.node, provider, 447, 25.5, "provider", status)
            provider.get_by_role("button", name="APIを削除", exact=True).press("Enter")
            modal = provider.get_by_role("dialog", name="削除対象の確認")
            expect(modal.get_by_text(f"削除するAPI：在庫（ID：{old}）", exact=True)).to_be_visible()
            expect(modal.get_by_text("API仕様の版：1.0", exact=True)).to_be_visible()
            expect(modal.get_by_text("指定の後継版：公開・提供確認済み", exact=True)).to_be_visible()
            expect(modal.get_by_text("現在有効な利用権レコード：0件", exact=True).first).to_be_visible()
            capture_scene(request.node, provider, 447, 29.5, "provider", modal)
            modal.get_by_role("button", name="削除する", exact=True).press("Enter")
            expect(provider).to_have_url(url + "/#/api/" + new)
            receipt = provider.get_by_text("APIを削除しました。監査記録は保持されます。", exact=True)
            expect(receipt).to_be_visible()
            expect(provider.get_by_role("heading", name="在庫・次期版", exact=True)).to_be_visible()
            assert api.get(old_url, headers=owner).status_code == 404
            assert api.get(new_url, headers=owner).raise_for_status().json()["published"] is True
            assert api.get(unrelated_url, headers=owner).raise_for_status().json() == unrelated_before
            assert api.get(next_version, headers=auth).status_code == 200
            with closing(sqlite3.connect(database)) as db:
                assert db.execute(
                    "SELECT count(*) FROM audit_events WHERE asset_id = ? AND action = 'delete'", (old,)
                ).fetchone() == (1,)
            capture_scene(request.node, provider, 447, 33.5, "provider", receipt)
            capture_image(
                request.node,
                f"versions/{width}-{mode}",
                provider,
                "old-version-deleted",
                "旧版削除後に同じ後継版へ戻り監査記録を保持する",
            )
            browser.close()
            return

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


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="narrow-light",
            marks=pytest.mark.case_detail("狭い画面の明色表示で旧版を取り消す"),
        ),
        pytest.param(
            390,
            "dark",
            id="narrow-dark",
            marks=pytest.mark.case_detail("狭い画面の暗色表示で旧版を取り消す"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色表示で旧版を取り消す"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色表示で旧版を取り消す"),
        ),
    ],
)
def test_cancel_deletion_of_old_version(tmp_path, request, width, mode):
    """旧版の削除確認は対象の版と影響を示し、取り消すと削除を送らない。"""
    database = tmp_path / "cancel-deletion.db"
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(database)}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        owner, user = headers(api, "provider"), headers(api, "consumer")
        old, old_url, _ = approved(api, owner, user)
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
        new_url = "/api/apis/" + new
        publish_asset(api, new_url, owner).raise_for_status()
        old_revision = api.get(old_url, headers=owner).raise_for_status().json()["revision"]
        api.put(
            old_url + "/version-retirement/sandbox",
            headers=owner,
            json={
                "successor": new,
                "revision": old_revision,
                "ends_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            },
        ).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 844})
        page.goto(url)
        page.get_by_role("button", name="提供チーム", exact=True).click()
        expect(page.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        page.goto(url + "/#/api/" + old)
        expect(page.get_by_role("heading", name="在庫", exact=True)).to_be_visible()

        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")

        def snapshot():
            with closing(sqlite3.connect(database)) as db:
                return (
                    db.execute(
                        "SELECT * FROM assets WHERE id IN (?, ?) ORDER BY id", (old, new)
                    ).fetchall(),
                    db.execute(
                        "SELECT * FROM access_rights WHERE asset_id IN (?, ?) ORDER BY id", (old, new)
                    ).fetchall(),
                    db.execute("SELECT * FROM audit_events ORDER BY id").fetchall(),
                )

        before = snapshot()
        assert len(before[0]) == 2 and before[1] and before[2]
        writes: list[str] = []
        page.on(
            "request",
            lambda observed: writes.append(observed.url) if observed.method == "DELETE" else None,
        )

        folder = f"version-delete-cancel/{width}-{mode}"
        capture_image(request.node, folder, page, "before-delete-confirmation", "削除確認を開く前の旧版")
        trigger = page.get_by_role("button", name="APIを削除", exact=True)
        trigger.press("Enter")
        modal = page.get_by_role("dialog", name="削除対象の確認")
        expect(modal.get_by_text(f"削除するAPI：在庫（ID：{old}）", exact=True)).to_be_visible()
        expect(modal.get_by_text("API仕様の版：1.0", exact=True)).to_be_visible()
        expect(modal.get_by_text("現在有効な利用権レコード：1件", exact=True)).to_be_visible()
        expect(modal.get_by_text("指定の後継版：公開・提供確認済み")).to_be_visible()
        expect(modal.get_by_text("監査記録は保持", exact=False)).to_be_visible()
        modal.get_by_role("button", name="キャンセル").press("Enter")
        expect(page).to_have_url(url + "/#/api/" + old)
        assert not writes
        assert snapshot() == before
        capture_image(
            request.node, folder, page, "deletion-cancelled", "削除を取り消して旧版の詳細に残る"
        )

        assert api.get(old_url, headers=owner).status_code == 200
        assert api.get(new_url, headers=owner).status_code == 200
        trigger.press("Enter")
        modal.get_by_role("button", name="削除する", exact=True).press("Enter")
        expect(page).to_have_url(url + "/#/api/" + new)
        expect(page.get_by_text("APIを削除しました。監査記録は保持されます。")).to_be_visible()
        assert len(writes) == 1 and f"/api/apis/{old}?" in writes[0]
        assert api.get(old_url, headers=owner).status_code == 404
        assert api.get(new_url, headers=owner).raise_for_status().json()["published"] is True
        with closing(sqlite3.connect(database)) as db:
            assert db.execute(
                "SELECT count(*) FROM audit_events WHERE asset_id = ? AND action = 'delete'", (old,)
            ).fetchone() == (1,)
        browser.close()
