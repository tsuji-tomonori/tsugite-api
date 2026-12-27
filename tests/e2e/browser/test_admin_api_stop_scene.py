"""合成した同じ商品版の停止確認を、管理者のブラウザーと実APIで照合する。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, SPEC, headers, invocation_headers
from tests.support.catalog_journey import navigate, open_product_page
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]

VIEWS = (
    pytest.param(390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色")),
    pytest.param(390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色")),
    pytest.param(1280, "light", id="standard-light", marks=pytest.mark.case_detail("1280pxの明色")),
    pytest.param(1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("1280pxの暗色")),
    pytest.param(1440, "light", id="wide-light", marks=pytest.mark.case_detail("1440pxの明色")),
    pytest.param(1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色")),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_admin_confirms_exact_api_version_stop(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """中止で送信せず、全環境の対象版だけ一時停止する。"""
    api, page, _ = portal_session
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    title = "合成配送追跡"
    snapshot = {**SPEC, "info": {**SPEC["info"], "version": "1.0.0"}}
    first, old = publish(
        api,
        owner,
        {
            **FORM,
            "name": title,
            "slug": "scene-stop-old",
            "spec": snapshot,
            "targets": {**FORM["targets"], "staging": "sample-staging"},
        },
    )
    second, current = publish(
        api,
        owner,
        {
            **FORM,
            "name": title + "・新版",
            "slug": "scene-stop-new",
            "version_of": old["id"],
            "spec": {**SPEC, "info": {**SPEC["info"], "version": "2.0.0"}},
        },
    )
    selected = api.get(first, headers=admin).raise_for_status().json()
    sibling = api.get(second, headers=admin).raise_for_status().json()
    assert selected["version_root"] == sibling["version_root"] == old["id"]
    assert old["id"] != current["id"]
    targets = [(first, old, "sandbox"), (first, old, "production"), (second, current, "sandbox")]
    for resource, _, env in targets:
        row = (
            api.post(
                resource + "/requests",
                json={"project": "finance", "environment": env, "reason": "合成の影響確認"},
                headers=user,
            )
            .raise_for_status()
            .json()
        )
        api.post(
            "/api/requests/" + row["id"],
            json={"action": "approve", "reason": "合成の審査", "revision": row["revision"]},
            headers=owner,
        ).raise_for_status()
    selected = api.get(first, headers=admin).raise_for_status().json()
    sibling = api.get(second, headers=admin).raise_for_status().json()
    credentials = invocation_headers(api, user)
    endpoints = [f"/api/invoke/{asset['id']}/{env}/finance/items" for _, asset, env in targets]

    def statuses() -> list[int]:
        return [api.get(path, headers=credentials).status_code for path in endpoints]

    assert statuses() == [200, 200, 200]
    endpoint = first + "/suspension"
    assert (
        api.put(
            endpoint, params={"suspended": True}, headers=owner, json={"stop_reason": "合成の停止試験"}
        ).status_code
        == 403
    )

    page.set_viewport_size({"width": width, "height": 940})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    # 未承認のステージングに対する実403を記録し、停止後の403とは区別する。
    denied_path = endpoints[0].replace("/sandbox/", "/staging/")
    denied = api.get(denied_path, headers=credentials)
    assert denied.status_code == 403
    request_id = denied.headers["x-request-id"]
    logs = (
        api.get("/api/access-logs", headers=admin, params={"scope": "audit", "asset_id": old["id"]})
        .raise_for_status()
        .json()
    )
    assert any(row["request_id"] == request_id and row["status"] == 403 for row in logs)
    navigate(page, "監査履歴")
    page.get_by_role("row").filter(has_text=request_id).click()
    page.get_by_role("link", name="対象APIを開く", exact=True).press("Enter")
    assert urlsplit(page.url).fragment == "/api/" + old["id"]
    open_product_page(page, "アクセス制御")
    panel = page.get_by_role("group", name="呼び出しの停止・再開")
    stop = panel.get_by_role("button", name="APIへのアクセスを一時停止", exact=True)
    writes: list[tuple[str, str, dict | None]] = []

    def record(wire: Request) -> None:
        path = urlsplit(wire.url).path
        if path.startswith("/api/") and wire.method in {"POST", "PUT", "PATCH", "DELETE"}:
            writes.append((wire.method, path, wire.post_data_json if wire.post_data else None))

    page.on("request", record)
    expect(panel.get_by_text("状態：稼働中", exact=True)).to_be_visible()
    expect(panel.get_by_text("停止中は、有効な利用権があっても呼び出せません。")).to_be_visible()
    expect(panel.get_by_role("link", name="通知画面を開く")).to_have_count(0)
    assert not writes
    capture_scene(request.node, page, 454, 12, "admin", stop)
    stop.press("Enter")
    modal = page.get_by_role("dialog", name="APIへのアクセスを一時停止しますか？")
    reason = modal.get_by_label("停止理由")
    expect(reason).to_be_focused()
    expect(reason).to_have_value("")
    expect(modal).to_contain_text("対象：" + title)
    expect(modal).to_contain_text("API仕様の版：1.0.0")
    expect(modal).not_to_contain_text("2.0.0")
    expect(modal).to_contain_text("全環境のすべての利用者に影響します。")
    expect(modal).to_contain_text("通知も送信しません。")
    if width == 390:
        assert modal.evaluate("(element) => element.getBoundingClientRect().width < innerWidth")
    assert not writes
    capture_scene(request.node, page, 454, 16.5, "admin", modal)
    capture_image(
        request.node,
        f"admin-stop/{width}-{theme}",
        page,
        "api-stop-confirmation",
        "対象の仕様版と全環境への影響、理由と確定・取消を同じ画面で確認",
    )

    note = "合成データの停止理由"
    reason.fill(note)
    reason.press("Escape")
    expect(modal).to_have_count(0)
    expect(stop).to_be_focused()
    stop.press("Enter")
    expect(reason).to_have_value(note)
    modal.get_by_role("button", name="キャンセル", exact=True).click()
    expect(modal).to_have_count(0)
    assert not writes and statuses() == [200, 200, 200]
    stop.press("Enter")
    expect(reason).to_have_value(note)
    with page.expect_response(
        lambda response: response.request.method == "PUT" and urlsplit(response.url).path == endpoint
    ) as saved:
        modal.get_by_role("button", name="停止する", exact=True).press("Enter")
    assert saved.value.ok
    assert parse_qs(urlsplit(saved.value.url).query) == {"suspended": ["true"]}
    expect(panel.get_by_role("button", name="APIへのアクセスを再開", exact=True)).to_be_visible()
    assert writes == [("PUT", endpoint, {"stop_reason": note})]
    assert statuses() == [403, 403, 200]
    after = api.get(first, headers=admin).raise_for_status().json()
    untouched = api.get(second, headers=admin).raise_for_status().json()
    assert (
        after["published"] and after["suspended"] and after["access_counts"] == selected["access_counts"]
    )
    for key in ("id", "revision", "published", "suspended", "access_counts"):
        assert untouched[key] == sibling[key]
    expect(panel.get_by_text("状態：一時停止中", exact=True), "[demo-api-stop-state]").to_be_visible()
    expect(
        page.get_by_role("status").filter(has_text="APIへのアクセスを一時停止しました")
    ).to_be_visible()
    notify = panel.get_by_role("link", name="通知画面を開く", exact=True)
    expect(notify).to_have_attribute("href", "#/notifications")
    capture_scene(request.node, page, 454, 21.5, "admin", panel.get_by_text("状態：一時停止中"))
    notify.press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/notifications")
    expect(page.get_by_role("link", name="利用者に通知を送る", exact=True)).to_be_visible()
    assert writes == [("PUT", endpoint, {"stop_reason": note})]

    page.get_by_role("link", name="利用者に通知を送る", exact=True).press("Enter")
    destination = page.get_by_label("送信先", exact=True)
    audience = "全利用者（所属プロジェクトを問わない）"
    if width >= 900:
        project = page.locator("#notify-project-choice-1")
        project.press("Enter")
        expect(destination, "[notice-destination-sync]").to_have_value(
            project.get_attribute("value") or ""
        )
        expect(project).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#notice-audience"), "[notice-recipient-review]").to_have_text(
            destination.locator("option:checked").inner_text()
        )
    destination.select_option("*")
    expect(page.locator("#notify-project-choice-0")).to_have_attribute("aria-pressed", "true")
    expect(destination.locator("option:checked")).to_have_text(audience)
    expect(page.locator("#notice-audience")).to_have_text(audience)
    notice_title = title + " 1.0.0 の一時停止"
    notice_body = "配送追跡の旧版を一時停止しています。"
    page.get_by_label("件名", exact=True).fill(notice_title)
    page.get_by_label("お知らせ本文", exact=True).fill(notice_body)
    send = page.get_by_role("button", name="通知を送信", exact=True)
    capture_scene(request.node, page, 454, 25.5, "admin", send)
    capture_image(
        request.node,
        f"admin-stop/{width}-{theme}",
        page,
        "global-stop-notice-compose",
        "停止後に全利用者へ明示通知",
    )
    with page.expect_response(
        lambda res: res.request.method == "POST" and urlsplit(res.url).path == "/api/notifications"
    ) as posted:
        send.press("Enter")
    assert posted.value.status == 201 and posted.value.request.post_data_json == {
        "asset_id": "",
        "project": "*",
        "title": notice_title,
        "body": notice_body,
    }
    notice_id = posted.value.json()["id"]
    receipt = page.get_by_role("region", name="通知の送信結果")
    expect(receipt).to_contain_text("通知ID " + notice_id)
    expect(receipt).to_contain_text("配信範囲：" + audience)
    sent_row = page.get_by_role("row").filter(has_text=notice_title)
    expect(sent_row).to_contain_text(notice_body)
    expect(sent_row).to_contain_text(audience)
    capture_scene(request.node, page, 454, 29.5, "admin", receipt)
    capture_image(
        request.node,
        f"admin-stop/{width}-{theme}",
        page,
        "global-stop-notice-sent",
        "確定した全利用者向け通知",
    )
    assert statuses() == [403, 403, 200]

    def received(who: dict[str, str]) -> dict:
        records = api.get("/api/notifications", headers=who).raise_for_status().json()["items"]
        return next(record for record in records if record["id"] == notice_id)

    auditor = headers(api, "auditor")
    assert api.get("/api/me", headers=auditor).raise_for_status().json()["projects"] == []
    assert received(auditor)["unread"]
    assert received(user)["unread"] and received(user)["body"] == notice_body
    browser = page.context.browser
    assert browser is not None
    consumer = browser.new_page(viewport={"width": width, "height": 940})
    try:
        open_portal(api, consumer, "利用チーム")
        consumer.get_by_label("表示モード", exact=True).select_option(theme)
        consumer.get_by_role("button", name="通知を開く", exact=False).press("Enter")
        delivered = consumer.get_by_role("row").filter(has_text=notice_title)
        expect(delivered).to_contain_text(notice_body)
        expect(delivered.get_by_role("cell", name="未読", exact=True)).to_be_visible()
        capture_scene(request.node, consumer, 454, 32.5, "consumer", delivered)
        capture_image(
            request.node,
            f"admin-stop/{width}-{theme}",
            consumer,
            "global-stop-notice-received",
            "本人が同じ通知を受信",
        )
        with consumer.expect_response(
            lambda res: (
                res.request.method == "PUT"
                and urlsplit(res.url).path == f"/api/notifications/{notice_id}/read"
            )
        ) as read:
            delivered.get_by_role("button", name="既読にする", exact=True).press("Enter")
        assert read.value.ok
        seen = delivered.get_by_role("cell", name="既読", exact=True)
        expect(seen).to_be_visible()
        capture_scene(request.node, consumer, 454, 36.5, "consumer", seen)
        capture_image(
            request.node,
            f"admin-stop/{width}-{theme}",
            consumer,
            "global-stop-notice-read",
            "本人だけが既読",
        )
        assert not received(user)["unread"] and received(auditor)["unread"]
    finally:
        consumer.close()
