"""提供者が利用者の操作を選び、送料1,400円のHTTPS応答と権限変更直後の転送停止を照合する。"""

import json
import os
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Response, expect, sync_playwright

from tests.e2e.browser.test_api_docs import delivery_service, delivery_spec
from tests.support.catalog import headers, publish_asset
from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.guide_pages import guide_page
from tests.support.portal_server import serve_portal


def test_person_operation_console(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """提供者が利用者の操作を選び、送料1,400円のHTTPS応答と権限変更直後の転送停止を照合する"""
    spec = delivery_spec()
    path = "/parcels/{parcel}/estimate"
    item = spec["paths"][path]
    item["get"] = {"summary": "見積を閲覧", "responses": {"200": {"description": "参照完了"}}}
    item["delete"] = {"summary": "見積を削除", "responses": {"200": {"description": "削除完了"}}}
    with delivery_service(tmp_path) as (target, cert, calls):
        cfg = tmp_path / "settings.json"
        cfg.write_text(
            json.dumps(
                {"targets": {"delivery-test": {**target, "owner": "supply", "environment": "sandbox"}}}
            )
        )
        env = {
            **os.environ,
            "HUB_SETTINGS_FILE": str(cfg),
            "TSUGITE_DEMO": "1",
            "SSL_CERT_FILE": str(cert),
            "DATABASE_URL": "sqlite:///" + str(tmp_path / "operations.db"),
        }
        with (
            serve_portal(env) as url,
            httpx.Client(base_url=url, trust_env=False) as api,
            sync_playwright() as pw,
        ):
            provider, consumer = (headers(api, u) for u in ("provider", "consumer"))
            api.patch(
                "/api/me/profile", headers=consumer, json={"revision": 0, "full_name": "佐藤 花子"}
            ).raise_for_status()
            asset = (
                api.post(
                    "/api/apis",
                    headers=provider,
                    json={
                        "name": "配送見積",
                        "slug": "delivery-estimate",
                        "summary": "配送する荷物の料金を見積もります。",
                        "owner": "supply",
                        "targets": {"sandbox": "delivery-test"},
                        "spec": spec,
                    },
                )
                .raise_for_status()
                .json()["id"]
            )
            publish_asset(api, f"/api/apis/{asset}", provider).raise_for_status()
            grant = (
                api.post(
                    f"/api/apis/{asset}/requests",
                    headers=consumer,
                    json={"project": "finance", "environment": "sandbox", "reason": "料金の計算"},
                )
                .raise_for_status()
                .json()
            )
            api.post(
                "/api/requests/" + grant["id"],
                headers=provider,
                json={"action": "approve", "reason": "見積の検算", "revision": grant["revision"]},
            ).raise_for_status()
            credential = (
                api.post(
                    "/api/credentials",
                    headers=consumer,
                    json={
                        "mode": "app",
                        "name": "送料計算アプリ",
                        "project": "finance",
                        "kind": "personal",
                        "ttl_minutes": 30,
                        "refresh_minutes": 15,
                        "api_ids": [asset],
                        "operations": {asset: ["POST " + path, "DELETE " + path]},
                        "users": [],
                    },
                )
                .raise_for_status()
                .json()
            )
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
            owner, user = (browser.new_page(viewport={"width": 1440, "height": 980}) for _ in range(2))
            with browser_evidence(request.node, "operation-permissions", owner, user) as capture:
                owner.goto(url)
                owner.get_by_role("button", name="提供チーム", exact=True).click()
                navigate(owner, "提供するAPI")
                owner.get_by_role("link", name="配送見積", exact=True).click()
                panel = owner.locator("details").filter(
                    has=owner.locator("summary").filter(has_text="利用者ごとの操作権限")
                )

                def open_policy() -> None:
                    if panel.get_attribute("open") is None:
                        panel.locator("summary").first.click()

                open_policy()
                panel.get_by_label("対象の利用者").select_option(label="consumer（佐藤 花子）")
                guide_page(panel.get_by_label("対象の利用者"), "operations-1")
                panel.get_by_role("button", name="権限を表示").click()
                open_policy()
                guide_page(panel.get_by_role("button", name="参照だけを選ぶ"), "operations-2")
                panel.get_by_role("button", name="参照だけを選ぶ").click()
                expect(panel.get_by_role("checkbox", name="GET " + path)).to_be_checked()
                expect(panel.get_by_role("checkbox", name="DELETE " + path)).not_to_be_checked()
                panel.get_by_role("checkbox", name="POST " + path).check()
                guide_page(panel.get_by_role("button", name="選んだ操作を保存"), "operations-3")
                with owner.expect_response(
                    lambda r: r.url.endswith("/operation-policy") and r.request.method == "PUT"
                ) as saved_policy:
                    panel.get_by_role("button", name="選んだ操作を保存").click()
                assert saved_policy.value.status == 200
                expect(
                    owner.get_by_text("consumer（佐藤 花子） の操作権限を保存しました")
                ).to_be_visible()
                open_policy()
                expect(panel.get_by_text("現在の設定　個別設定 · 2 操作を許可")).to_be_visible()
                panel.scroll_into_view_if_needed()
                capture(
                    owner, "selected", "提供者が利用者の見積参照・計算を許可し、削除を除外した操作権限"
                )
                user.goto(url)
                user.get_by_role("button", name="利用チーム", exact=True).click()
                navigate(user, "APIカタログ")
                user.get_by_role("link", name="配送見積", exact=True).click()
                docs = user.get_by_role("heading", name="API仕様", exact=True).locator("..")
                expect(docs.locator("summary").filter(has_text="GET " + path)).to_have_count(0)
                expect(docs.locator("summary").filter(has_text="DELETE " + path)).to_have_count(0)
                docs.locator("summary").filter(has_text="POST " + path).press("Enter")
                docs.get_by_label("parcel（path）").fill("JP17")
                docs.get_by_label("送信するリクエスト本文").fill('{"packages":4}')
                guide_page(docs.get_by_role("button", name="認証して実行"), "invoke-4")
                run = docs.get_by_role("button", name="認証して実行")
                with (
                    user.expect_response(
                        lambda r: "/credentials/" + credential["id"] + "/token-exchange" in r.url
                    ) as token,
                    user.expect_response(lambda r: "/invoke/" in r.url) as invocation,
                ):
                    run.click()
                assert token.value.ok and invocation.value.status == 200
                trace = invocation.value.headers["x-request-id"]
                received = invocation.value.request
                assert received.header_value("x-tsugite-key-id") is None
                matches_issued_token = (
                    received.header_value("authorization")
                    == "Bearer " + token.value.json()["access_token"]
                )
                assert matches_issued_token, "短期トークンを転送する"
                assert calls == [("/parcels/JP17/estimate", {}, {"packages": 4}, trace)]
                expect(docs.locator('pre[aria-live="polite"]')).to_contain_text('"cost": 1400')
                capture(
                    user,
                    "delegate",
                    "利用者とアプリがともに許可された見積計算を短期トークンで実行。HTTPS応答は1,400円",
                )
                panel.get_by_role("button", name="すべて外す").click()
                with owner.expect_response(
                    lambda r: r.url.endswith("/operation-policy") and r.request.method == "PUT"
                ) as saved_policy:
                    panel.get_by_role("button", name="選んだ操作を保存").click()
                assert saved_policy.value.status == 200
                expect(
                    owner.get_by_text("consumer（佐藤 花子） の操作権限を保存しました")
                ).to_be_visible()
                assert (
                    api.get(f"/api/apis/{asset}/operation-policy", headers=provider).json()[
                        "permissions"
                    ]["consumer"]
                    == []
                )
                denied = api.post(
                    "/api/invoke/delivery-estimate/sandbox/finance/parcels/JP17/estimate",
                    headers={"Authorization": "Bearer " + token.value.json()["access_token"]},
                    json={"packages": 4},
                )
                assert denied.status_code == 403 and len(calls) == 1
                user.reload()
                expect(docs).to_be_visible(timeout=30000)
                expect(
                    docs.get_by_text("この利用者と認証情報で許可されている操作はありません。")
                ).to_be_visible()
                navigate(user, "APIキー")
                app = user.get_by_role("row").filter(
                    has=user.get_by_role("rowheader", name="送料計算アプリ")
                )
                for width, mode in ((390, "light"), (390, "dark"), (1440, "dark"), (1440, "light")):
                    user.set_viewport_size({"width": width, "height": 980})
                    user.get_by_label("表示モード").select_option(mode)
                    expect(user.locator("html")).to_have_attribute("data-mode", mode)
                    expect(app.get_by_text("有効", exact=True)).to_be_visible()
                    expect(app.get_by_text("配送見積", exact=True)).to_be_visible()
                    expect(app.get_by_text("POST " + path, exact=True)).to_be_visible()
                    operation = app.get_by_text("DELETE " + path, exact=True)
                    if width == 390:
                        region = user.get_by_role("region", name="APIキー一覧")
                        assert region.evaluate("el => el.scrollWidth <= el.clientWidth"), (
                            "[app-scope-mobile-no-overflow] 390pxで一覧を横移動せず読めます"
                        )
                        expect(app.get_by_text("対象API・許可操作", exact=True)).to_be_visible()
                        operation.scroll_into_view_if_needed()
                        assert region.evaluate("el => el.scrollLeft === 0"), (
                            "[app-scope-mobile-no-overflow] 対象操作へ移動しても一覧を横移動しません"
                        )
                        expect(operation).to_be_in_viewport(ratio=1)
                        expect(app.get_by_text("配送見積", exact=True)).to_be_in_viewport()
                        if mode == "dark":
                            capture(
                                user,
                                "app-scope-mobile",
                                "390pxの縦並びで対象APIとアプリに許可した操作を確認",
                            )
                    else:
                        expect(operation).to_be_in_viewport()
                    expect(app).not_to_contain_text("GET " + path)
                    expect(app).to_contain_text("アプリと利用者本人の両方に許可された操作")
                    assert user.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                capture(
                    user,
                    "app-scope",
                    "本人の権限と区別して、アプリの対象API・設定した2操作・有効状態を確認",
                )
                policy_url = f"/api/apis/{asset}/operation-policy"

                def own_policy() -> dict:
                    return api.get(policy_url, headers=provider).raise_for_status().json()["permissions"]

                def app_configuration() -> dict:
                    rows = api.get("/api/keys", headers=consumer).raise_for_status().json()
                    return next(row for row in rows if row["id"] == credential["id"])

                app_before = app_configuration()
                assert set(app_before["operations"]) == {asset}
                assert set(app_before["operations"][asset]) == {"DELETE " + path, "POST " + path}
                assert not app_before["revoked"]
                other_policies = {key: value for key, value in own_policy().items() if key != "consumer"}
                operations = [
                    panel.get_by_role("checkbox", name=method + " " + path, exact=True)
                    for method in ("GET", "POST", "DELETE")
                ]
                inherit = panel.get_by_role("button", name="個別設定を解除して継承", exact=True)

                def policy_is_put(response: Response) -> bool:
                    return response.request.method == "PUT" and response.url.endswith(policy_url)

                def reload_subject(mode: str) -> None:
                    owner.reload()
                    expect(panel).to_be_visible(timeout=30000)
                    expect(owner.locator("html")).to_have_attribute("data-mode", mode)
                    open_policy()
                    panel.get_by_label("対象の利用者").select_option(label="consumer（佐藤 花子）")
                    panel.get_by_role("button", name="権限を表示", exact=True).click()

                for width, mode in ((390, "light"), (390, "dark"), (1440, "light"), (1440, "dark")):
                    owner.set_viewport_size({"width": width, "height": 980})
                    owner.get_by_label("表示モード", exact=True).select_option(mode)
                    expect(owner.locator("html")).to_have_attribute("data-mode", mode)
                    open_policy()
                    if (width, mode) != (390, "light"):
                        panel.get_by_role("button", name="すべて外す", exact=True).click()
                        with owner.expect_response(policy_is_put) as stopped:
                            panel.get_by_role("button", name="選んだ操作を保存", exact=True).click()
                        assert stopped.value.status == 200
                        assert stopped.value.request.post_data_json == {
                            "subject": "consumer",
                            "operations": [],
                        }
                    reload_subject(mode)
                    expect(panel.get_by_text("現在の設定　個別設定 · 0 操作を許可")).to_be_visible()
                    expect(
                        panel.get_by_text(
                            "選択をすべて外して保存すると、この利用者の呼び出しを停止します。"
                        )
                    ).to_be_visible()
                    for checkbox in operations:
                        expect(checkbox).not_to_be_checked()
                    assert own_policy() == {**other_policies, "consumer": []}
                    suffix = f"{width}-{mode}"
                    inherit.scroll_into_view_if_needed()
                    capture(
                        owner, "individual-zero-" + suffix, "0操作を個別設定し、呼び出しを停止した状態"
                    )
                    with owner.expect_response(policy_is_put) as restored:
                        inherit.click()
                    assert restored.value.status == 200
                    assert restored.value.request.post_data_json == {
                        "subject": "consumer",
                        "operations": None,
                    }
                    expect(
                        panel.get_by_text("現在の設定　APIの利用権と認証情報の範囲を継承"),
                        "[operation-policy-inherit-indicator]",
                    ).to_be_visible()
                    reload_subject(mode)
                    expect(
                        panel.get_by_text("現在の設定　APIの利用権と認証情報の範囲を継承"),
                        "[operation-policy-inherit-after-reload]",
                    ).to_be_visible()
                    expect(inherit).to_have_count(0)
                    for checkbox in operations:
                        expect(checkbox).to_be_checked()
                    assert own_policy() == other_policies
                    assert app_configuration() == app_before
                    panel.get_by_text(
                        "現在の設定　APIの利用権と認証情報の範囲を継承"
                    ).scroll_into_view_if_needed()
                    capture(
                        owner,
                        "approval-inherited-" + suffix,
                        "再読込後も個別設定はなく、承認済みの範囲を継承",
                    )
                user.once("dialog", lambda dialog: dialog.accept())
                app.get_by_role("button", name="APIキーを失効").click()
                expect(app.get_by_text("失効済み", exact=True)).to_be_visible()
                expect(app).to_contain_text("失効前の設定です。現在は実行できません。")
                expect(app.get_by_role("button")).to_have_count(0)
                capture(
                    user, "app-revoked", "失効後も設定を参照でき、トークン取得や更新の操作は表示しない"
                )
            browser.close()
            request.node.user_properties.append(
                (
                    "finding",
                    "利用者に参照・計算、アプリに計算・削除を許可し、両方の範囲内である計算だけをAPI仕様に表示。新しいBearerで4個分1,400円を取得。提供者が全操作を外した後は発行済みトークンを403で拒否し、追加のHTTPS転送は0件。",
                )
            )
