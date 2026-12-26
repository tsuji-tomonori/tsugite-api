"""ログイン中のポータルで三方式のAPIキーを発行し、有効期間の変更、実時間での更新、シークレット変更、失効を確かめる。"""

import hashlib
import os
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Locator, Page, Route, expect, sync_playwright

from tests.e2e.browser.test_theme_contract import contrast
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import browser_evidence, choose_view, navigate
from tests.support.guide_pages import guide_page
from tests.support.portal_server import serve_portal


def issued_app_on_mobile(page: Page, label: str) -> Locator:
    """発行直後、秘密の表示を閉じてから390pxでアプリの公開情報を読み直す。"""
    page.set_viewport_size({"width": 390, "height": 844})
    row = page.get_by_role("row").filter(has=page.get_by_role("rowheader", name=label, exact=True))
    expect(row.get_by_text("アプリ（ユーザー委任）", exact=True)).to_be_visible()
    expect(row.get_by_text("トークン有効期限 10分 更新開始 5分後", exact=True)).to_be_visible()
    expect(row.get_by_text("GET /items", exact=True)).to_be_visible()
    expect(row.get_by_text("利用者 consumer（佐藤 花子）", exact=True)).to_be_visible()
    expect(page.locator('[id^="credential-value-"]')).to_have_count(0)
    assert page.get_by_role("region", name="APIキー一覧").evaluate(
        "el => el.scrollWidth <= el.clientWidth + 1"
    ), "[issued-app-mobile-scope] 発行した操作と期限を横移動なしで確認できる"
    return row


def test_credentials_console(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """ブラウザーで3方式を発行し、実時計で1分後に更新、シークレット変更・失効まで確認する"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "cred.db")}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        provider, user, admin = (headers(api, r) for r in ("provider", "consumer", "admin"))
        api.patch(
            "/api/me/profile", headers=user, json={"revision": 0, "full_name": "佐藤 花子"}
        ).raise_for_status()
        asset, _, path = approved(api, provider, user)
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"unit_id": "finance", "subject": "consumer", "title": "担当", "leader": True},
        ).raise_for_status()
        api.put(
            "/api/credential-limits/apis/" + asset, headers=provider, json={"max_minutes": 30}
        ).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.on("dialog", lambda dialog: dialog.accept())
        result_labels = {"bearer": "試用トークン", "app": "棚卸アプリ", "system": "夜間集計"}
        with browser_evidence(request.node, "credentials", page, page) as capture:
            page.goto(url)
            with page.expect_response(lambda response: response.url == url + "/api/me") as me:
                page.get_by_role("button", name="利用チーム", exact=True).click()
            assert me.value.ok
            navigate(page, "プロジェクト")
            page.get_by_role("link", name="finance", exact=True).click()
            unit = page.locator(".box").filter(has=page.get_by_role("heading", name="利用設定"))
            guide_page(unit.get_by_role("button", name="アクセストークンの上限を設定"), "limits-1")
            unit.get_by_role("button", name="アクセストークンの上限を設定").click()
            guide_page(unit.get_by_label("この範囲の上限（分）"), "limits-2")
            unit.get_by_label("この範囲の上限（分）").fill("15")
            guide_page(unit.get_by_role("button", name="有効期限の上限を保存"), "limits-3")
            unit.get_by_role("button", name="有効期限の上限を保存").click()
            expect(page.get_by_text("有効期限の上限を保存しました")).to_be_visible()
            capture(page, "project-limit", "プロジェクトのリーダーがアクセストークンの上限を15分に設定")
            navigate(page, "APIキー")
            # Mask one-time values also for failure screenshots.
            page.add_style_tag(
                content="#credential-value-secret,#credential-value-token{color:transparent!important}"
            )
            create = page.get_by_role("link", name="APIキーを作成", exact=True)
            create.click()
            expect(page).to_have_url(url + "/#/keys/create")
            expect(page.get_by_role("heading", name="APIキー一覧")).to_have_count(0)
            page.get_by_role("button", name="発行条件を確認").click()
            expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
            page.get_by_label("APIキーの名前").fill("中止したキー")
            page.get_by_role("link", name="キャンセル").click()
            expect(page).to_have_url(url + "/#/keys")
            expect(page.get_by_label("発行先プロジェクト")).to_have_count(0)
            expect(page.get_by_text("中止したキー")).to_have_count(0)
            page.go_back()
            expect(page.get_by_label("発行先プロジェクト")).to_be_visible()
            expect(page.get_by_label("APIキーの名前")).to_have_value("")
            page.go_forward()
            expect(create).to_be_visible()
            for mode, label in result_labels.items():
                page.get_by_role("link", name="APIキーを作成", exact=True).click()
                page.get_by_label("発行先プロジェクト").select_option("finance")
                if mode == "bearer":
                    guide_page(page.get_by_role("button", name="発行条件を確認"), "credential-1")
                page.get_by_role("button", name="発行条件を確認").click()
                expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
                page.get_by_label("APIキーの名前").fill(label)
                choose_view(page, "cred-mode", mode)
                if mode == "bearer":
                    guide_page(page.get_by_label("APIキーの名前"), "credential-2")
                page.get_by_label("対象APIの選び方").select_option("selected")
                page.locator("#cred-api-list").get_by_label("在庫", exact=True).check()
                page.get_by_label("在庫で許可する操作").select_option("selected")
                page.get_by_label("GET /items", exact=True).check()
                if mode == "app":
                    page.get_by_label("APIキーの所有者").select_option("shared")
                    page.get_by_label("アプリを利用できる人").select_option("selected")
                    page.get_by_label("consumer（佐藤 花子）", exact=True).check()
                if mode == "system":
                    expect(page.get_by_label("APIキーの所有者")).to_be_disabled()
                ttl = page.get_by_label("トークンの有効期限（分）")
                expect(ttl).to_have_attribute("max", "15")
                ttl.fill("10")
                page.get_by_label("更新を開始できる経過時間（分）").fill(
                    "1" if mode == "bearer" else "5"
                )
                if mode == "app":
                    capture(
                        page,
                        "application-grant",
                        "利用者とOpenAPIの操作を選び、10分の有効期限と5分後の更新開始を設定",
                    )
                if mode == "bearer":
                    guide_page(ttl, "credential-3")
                    guide_page(
                        page.get_by_role("button", name="APIキーを発行", exact=True), "credential-4"
                    )
                page.get_by_role("button", name="APIキーを発行", exact=True).click()
                output = page.locator("#credential-value-" + ("token" if mode == "bearer" else "secret"))
                expect(output).to_have_count(0)
                page.get_by_role("button", name="秘密の値を表示", exact=True).click()
                expect(output).to_be_visible()
                if mode == "bearer":
                    value = output.inner_text()
                    issued_at = time.monotonic()
                    assert api.get(path, headers={"Authorization": "Bearer " + value}).is_success
                else:
                    client_id = (
                        page.locator("#credential-value-client-id").inner_text().split("　", 1)[1]
                    )
                    secret = output.inner_text()
                    token = api.post(
                        "/api/auth/token",
                        headers=user if mode == "app" else {},
                        json={"client_id": client_id, "client_secret": secret},
                    )
                    token.raise_for_status()
                    assert api.get(
                        path, headers={"Authorization": "Bearer " + token.json()["access_token"]}
                    ).is_success
                page.get_by_role("button", name="秘密の表示を閉じる").click()
                expect(output).to_have_count(0)
                expect(page.get_by_role("rowheader", name=label, exact=True)).to_be_visible()
                if mode == "app":
                    row = issued_app_on_mobile(page, label)
                    capture(row, "issued-app-mobile", "秘密を閉じ、発行した操作と期限を狭幅で確認")
                    page.set_viewport_size({"width": 1440, "height": 960})
                if mode == "bearer":
                    record = page.get_by_role("row").filter(
                        has=page.get_by_role("rowheader", name=label, exact=True)
                    )
                    guide_page(
                        record.get_by_role("button", name="アクセストークンを取得・更新"),
                        "keys-2",
                        "rotate-1",
                    )
                    record.get_by_role("button", name="アクセストークンを取得・更新").click()
                    expect(output).to_have_count(0)
                    page.get_by_role("button", name="秘密の値を表示", exact=True).click()
                    expect(output).to_be_visible()
                    assert (
                        hashlib.sha256(output.inner_text().encode()).digest()
                        == hashlib.sha256(value.encode()).digest()
                    )
                    page.get_by_role("button", name="秘密の表示を閉じる").click()
            client = page.get_by_role("row").filter(
                has=page.get_by_role("rowheader", name="夜間集計", exact=True)
            )
            guide_page(client.get_by_role("button", name="シークレットを更新"), "rotate-2")
            client.get_by_role("button", name="シークレットを更新").click()
            expect(page.locator("#credential-value-secret")).to_have_count(0)
            page.get_by_role("button", name="秘密の値を表示", exact=True).click()
            expect(page.locator("#credential-value-secret")).to_be_visible()
            page.get_by_role("button", name="秘密の表示を閉じる").click()
            expect(page.locator("#credential-value-secret")).to_have_count(0)
            assert (
                api.post(
                    "/api/auth/token", json={"client_id": client_id, "client_secret": secret}
                ).status_code
                == 401
            )
            guide_page(page.get_by_role("rowheader", name="試用トークン", exact=True), "keys-1")
            page.set_viewport_size({"width": 1440, "height": 1440})
            guide_page(page.get_by_role("link", name="APIキーを作成", exact=True), "keys-3")
            capture(page, "credentials", "短期Bearer・アプリ・システム認証の一覧と対象操作、更新条件")
            live = page.get_by_role("row").filter(
                has=page.get_by_role("rowheader", name="試用トークン", exact=True)
            )
            display = page.locator("#credential-value-token")
            # Exercise the selected one-minute interval using the server's real clock.
            time.sleep(max(0, 61 - (time.monotonic() - issued_at)))
            live.get_by_role("button", name="アクセストークンを取得・更新").click()
            expect(display).to_have_count(0)
            page.get_by_role("button", name="秘密の値を表示", exact=True).click()
            expect(display).to_be_visible()
            renewed = display.inner_text()
            assert hashlib.sha256(renewed.encode()).digest() != hashlib.sha256(value.encode()).digest()
            assert api.get(path, headers={"Authorization": "Bearer " + renewed}).is_success
            page.get_by_role("button", name="秘密の表示を閉じる").click()
            expect(display).to_have_count(0)
            guide_page(live.get_by_role("button", name="APIキーを失効"), "rotate-3")
            live.get_by_role("button", name="APIキーを失効").click()
            expect(live.get_by_text("失効済み", exact=False)).to_be_visible()
            assert api.get(path, headers={"Authorization": "Bearer " + value}).status_code in (401, 403)
            assert api.get(path, headers={"Authorization": "Bearer " + renewed}).status_code in (
                401,
                403,
            )
        browser.close()


def test_filter_credentials_by_project(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """390pxでは選択したプロジェクトの状態と対象だけを横移動せずに確認できる。"""
    filter_credentials_by_project(tmp_path, request, width=390, mode="dark")


def test_filter_credentials_by_project_desktop_light(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """通常幅の明色表示は従来の見出しを保ち、選択したプロジェクトの状態だけを表示する。"""
    filter_credentials_by_project(tmp_path, request, width=1440, mode="light")


def test_filter_credentials_by_project_mobile_light(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """390pxの明色でも失効状態と許可操作を横移動なしで読める。"""
    filter_credentials_by_project(tmp_path, request, width=390, mode="light")


def test_filter_credentials_by_project_desktop_dark(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """通常幅の暗色でも見出しと失効状態を区別し、絞り込みを維持する。"""
    filter_credentials_by_project(tmp_path, request, width=1440, mode="dark")


def filter_credentials_by_project(
    tmp_path: Path, request: pytest.FixtureRequest, *, width: int, mode: str
) -> None:
    """絞り込み前後で認証方式と失効状態を保ち、選択したプロジェクトの行だけを表示する。"""
    # 既存の読み取りAPIの合成応答を使い、認証情報の発行・失効は行わない。
    base = {
        "creator": "consumer",
        "api_ids": [],
        "ttl_minutes": 60,
        "refresh_minutes": 45,
        "kind": "personal",
        "revoked": False,
    }
    keys = [
        dict(base, id="demo-finance-key", name="財務照会", project="finance", mode="bearer"),
        dict(
            base,
            id="demo-research-key",
            name="調査用アプリ",
            project="research",
            mode="app",
            revoked=True,
            kind="shared",
        ),
    ]
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "filter.db")}
    with serve_portal(env) as demo_url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.add_init_script(f"localStorage.setItem('visual-mode', '{mode}')")
        requests: list[str] = []

        def keys_for_demo(route: Route) -> None:
            requests.append(route.request.method)
            route.fulfill(json=keys)

        page.route(demo_url + "/api/keys", keys_for_demo)
        with browser_evidence(request.node, "credential-project", page, page) as capture:
            page.goto(demo_url)
            page.get_by_role("button", name="利用チーム", exact=True).click()
            navigate(page, "APIキー")
            expect(page.locator("html")).to_have_attribute("data-mode", mode)
            directory = page.get_by_role("table", name="APIキー一覧")
            finance = directory.get_by_role("row").filter(has_text="財務照会")
            research = directory.get_by_role("row").filter(has_text="調査用アプリ")
            expect(finance).to_be_visible()
            expect(research).to_be_visible()
            selector = page.get_by_label("表示するプロジェクト")
            status = page.locator("#credential-directory-count")
            expect(status).to_have_text("2件を表示（全2件）")
            capture(page, f"credentials-project-all-{width}-{mode}", "プロジェクト絞り込み前に2件を表示")
            before_filter = tuple(requests)
            assert set(before_filter) == {"GET"}
            selector.focus()
            selector.select_option("research")
            expect(status).to_have_text("1件を表示（全2件）")
            assert finance.count() == 0, "[credential-project-only]"
            expect(research).to_be_visible()
            expect(research.get_by_text("アプリ（ユーザー委任）", exact=True)).to_be_visible()
            revoked = research.get_by_text("失効済み", exact=True)
            expect(revoked).to_be_visible()
            value = contrast(revoked)
            assert value >= 4.5, (
                f"[credential-directory-contrast] 失効状態の文字コントラスト {value:.2f}対1"
            )
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if width == 390:
                region = page.get_by_role("region", name="APIキー一覧")
                client, content = region.evaluate("el => [el.clientWidth, el.scrollWidth]")
                assert content <= client + 1, (
                    f"[credential-directory-width] 表を横に動かさず対象APIと状態を確認できる ({content}/{client}px)"
                )
                expect(research.get_by_text("対象API・許可操作", exact=True)).to_be_visible()
                expect(research.get_by_text("利用を承認されたすべてのAPI", exact=True)).to_be_visible()
            else:
                expect(directory.get_by_role("columnheader", name="状態・期限")).to_be_visible()
            expect(research.get_by_role("button", name="APIキーを失効")).to_have_count(0)
            expect(research.get_by_text("操作なし", exact=True)).to_be_visible()
            expect(selector).to_be_focused()
            capture(
                page,
                f"credentials-project-selected-{width}-{mode}",
                "対象プロジェクトに絞り、失効済みの認証情報を確認",
            )
            selector.select_option("")
            expect(finance).to_be_visible()
            expect(research).to_be_visible()
            expect(status).to_have_text("2件を表示（全2件）")
            assert tuple(requests) == before_filter
        browser.close()
