"""提供者が画面で利用件数ルールと共有送信枠を設定できることを確認する。"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time, timedelta
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, approved, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


def test_provider_changes_traffic_limits(portal_session: PortalSession) -> None:
    """共有送信枠の解除対象を確認し、取消時は入力と設定を保ち、確定時だけ一度解除する。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    _, url, _ = approved(api, owner, user)
    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    page.get_by_role("button", name="共有送信枠を確認").click()
    rate = page.locator("#rate-sandbox")
    group = page.locator("fieldset").filter(has=rate)
    rate.fill("5")
    group.get_by_label("同時に許す件数").fill("12")
    group.get_by_role("button", name="送信枠を保存").click()
    clear = group.get_by_role("button", name="送信枠を解除")
    expect(clear).to_be_visible()
    limits = {"sandbox": {"rate": 5, "burst": 12}}
    assert api.get(url + "/traffic-limits", headers=owner).json() == limits
    capture(group, "shared-traffic-limit", "提供者が検証環境の持続レートと集中件数を保存")

    writes: list[str] = []

    def track(request: Request) -> None:
        path = urlsplit(request.url).path
        if request.method == "PUT" and "/traffic-limits/" in path:
            writes.append(path)

    page.on("request", track)
    rate.fill("8")
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as cancelled:
        clear.press("Enter")
    assert cancelled.value.type == "confirm"
    message = cancelled.value.message
    assert "「在庫」の検証環境の共有送信枠を解除" in message
    assert "全プロジェクト" in message and "プロジェクト別の利用上限は変わりません" in message
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert writes == [], "[traffic-clear-cancel] 取消時に共有送信枠を更新した"
    expect(rate).to_have_value("8")
    assert api.get(url + "/traffic-limits", headers=owner).json() == limits

    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_event("dialog") as accepted:
        clear.click()
    assert accepted.value.message == message
    expect(clear).to_have_count(0)
    assert writes == [url + "/traffic-limits/sandbox"]
    assert api.get(url + "/traffic-limits", headers=owner).json() == {}


@pytest.mark.parametrize(
    ("width", "mode", "valid"),
    [
        pytest.param(
            390,
            "light",
            1,
            id="mobile-light",
            marks=pytest.mark.case_detail("390pxの明色で下限を保存する。"),
        ),
        pytest.param(
            390,
            "dark",
            100_000_000,
            id="mobile-dark",
            marks=pytest.mark.case_detail("390pxの暗色で上限を保存する。"),
        ),
        pytest.param(
            1440,
            "light",
            100_000_000,
            id="desktop-light",
            marks=pytest.mark.case_detail("通常幅の明色で上限を保存する。"),
        ),
        pytest.param(
            1440,
            "dark",
            1,
            id="desktop-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で下限を保存する。"),
        ),
    ],
)
def test_alert_threshold_recovery(
    portal_session: PortalSession, width: int, mode: str, valid: int
) -> None:
    """不正なしきい値を項目の直下で直せるようにし、選んだ条件は有効な値でだけ1件保存する。"""
    api, page, capture = portal_session
    owner = headers(api, "provider")
    approved(api, owner, headers(api, "consumer"))
    before = api.get("/api/alerts", headers=owner).raise_for_status().json()
    assert before == []
    page.set_viewport_size({"width": width, "height": 844})
    page.goto(str(api.base_url))
    page.get_by_role("button", name="提供チーム", exact=True).click()
    expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_be_visible(timeout=15000)
    page.get_by_label("表示モード", exact=True).select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "アラート")
    page.get_by_role("link", name="利用件数のアラートを設定", exact=True).click()
    threshold = page.locator("#alert-threshold")
    minutes = page.locator("#alert-minutes")
    target = page.locator("#alert-target")
    on_reach = page.locator("#alert-action")
    expect(threshold).to_have_js_property("required", True)
    minutes.select_option("15")
    on_reach.select_option("notify")
    original_target = target.input_value()
    asset_id, project, environment = original_target.split("/")
    error = page.locator("#alert-threshold-error")
    save = page.get_by_role("button", name="ルールを保存", exact=True)
    payloads: list[dict[str, object]] = []

    def track(request: Request) -> None:
        if request.method == "PUT" and urlsplit(request.url).path == "/api/alerts":
            payloads.append(request.post_data_json)

    page.on("request", track)
    for invalid in ("", "十", "0", "100000001"):
        threshold.fill(invalid)
        expect(error).to_have_count(0)
        save.press("Enter")
        expect(threshold, "[alert-threshold-focus]").to_be_focused()
        expect(threshold).to_have_attribute("aria-invalid", "true")
        expect(threshold).to_have_attribute("aria-describedby", "alert-threshold-error")
        expect(threshold).to_have_value(invalid)
        expect(error).to_have_text("しきい値は1から100000000までの整数で入力してください。")
        expect(page.locator("label:has(#alert-threshold) + #alert-threshold-error")).to_be_visible()
        expect(minutes).to_have_value("15")
        expect(target).to_have_value(original_target)
        expect(on_reach).to_have_value("notify")
        assert payloads == [], "[alert-threshold-no-invalid-save]"
        assert api.get("/api/alerts", headers=owner).raise_for_status().json() == before
        if invalid == "十":
            capture(page, "alert-threshold-invalid", "数でないしきい値を該当欄で案内し、他の選択を保持")
    threshold.fill(str(valid))
    expect(error).to_have_count(0)
    expect(threshold).not_to_have_attribute("aria-invalid", "true")
    with page.expect_response(
        lambda r: r.request.method == "PUT" and urlsplit(r.url).path == "/api/alerts"
    ) as saved:
        save.press("Enter")
    assert saved.value.ok
    expected = {
        "asset_id": asset_id,
        "project": project,
        "environment": environment,
        "threshold": valid,
        "minutes": 15,
        "stop": False,
        "enabled": True,
    }
    assert payloads == [expected]
    rows = api.get("/api/alerts", headers=owner).raise_for_status().json()
    assert len(rows) == 1 and {key: rows[0][key] for key in expected} == expected
    table = page.get_by_role("table", name="設定済みのルール", exact=True)
    expect(table.get_by_text(f"{valid}件", exact=True)).to_be_visible()
    capture(page, "alert-threshold-saved", "正しい境界値に直すと同じ対象の設定が一件保存される")


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390pxの明色でUTC期間と個別・共有の履歴を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("390pxの暗色でUTC期間と個別・共有の履歴を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色でUTC期間と個別・共有の履歴を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色でUTC期間と個別・共有の履歴を確認する。"),
        ),
    ),
)
def test_alert_period_and_history_reason(portal_session: PortalSession, width: int, mode: str) -> None:
    """提供者のUTC表示と、利用者本人の同じ429履歴に示す制限の違いを確認する。"""
    api, provider, capture = portal_session
    owner, consumer = (headers(api, role) for role in ("provider", "consumer"))
    asset, url, path = approved(api, owner, consumer)
    token = invocation_headers(api, consumer)
    rule = {
        "asset_id": asset,
        "project": "finance",
        "environment": "sandbox",
        "minutes": 1440,
        "threshold": 1,
        "stop": True,
    }
    api.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    viewport = {"width": width, "height": 900}
    provider.set_viewport_size(viewport)
    open_portal(api, provider, "提供チーム")
    provider.get_by_label("表示モード").select_option(mode)
    expect(provider.locator("html")).to_have_attribute("data-mode", mode)
    navigate(provider, "アラート")
    table = provider.get_by_role("table", name="設定済みのルール", exact=True)
    rollover = table.get_by_text("この個別上限による解除予定", exact=False)
    expect(table).to_contain_text("finance")
    expect(table).to_contain_text("検証")
    expect(rollover).to_have_count(0)
    notices = api.get("/api/notifications/count", headers=consumer).raise_for_status().json()["unread"]
    assert api.get(path, headers=token).status_code == 200
    stopped = api.get(path, headers=token)
    assert stopped.status_code == 429 and "Retry-After" not in stopped.headers
    assert api.get("/api/notifications/count", headers=consumer).json()["unread"] == notices + 1

    observed_day = datetime.now(UTC).date()
    provider.reload()
    expect(rollover).to_be_visible(timeout=30_000)
    start = datetime.combine(observed_day, time(), UTC)
    start_text = start.strftime("%Y-%m-%d 00:00:00 UTC")
    boundary = (start + timedelta(days=1)).strftime("%Y-%m-%d 00:00:00 UTC")
    expect(table.get_by_text(f"{start_text} ～ {boundary}", exact=True)).to_be_visible()
    expect(rollover).to_have_text(f"この個別上限による解除予定：{boundary}")
    expect(table.get_by_text("この期間の上限到達通知を記録しました。", exact=True)).to_be_visible()
    expect(table.get_by_text("到達時の呼び出しの実応答：HTTP 200", exact=True)).to_be_visible()
    expect(
        table.get_by_text("このプロジェクト別期間上限による HTTP 429 を確認しました。", exact=True)
    ).to_be_visible()
    public = api.get("/api/alerts", headers=owner).raise_for_status().json()[0]
    assert public["observation"] == {
        "threshold_notice_recorded": True,
        "threshold_response_status": 200,
        "project_period_rejection_observed": True,
    }
    assert "trigger_request_id" not in public and "period_rejection_ref" not in public
    assert api.get("/api/alerts", headers=consumer).raise_for_status().json()[0]["observation"] is None
    expect(provider.get_by_text("他の制限は残ります", exact=False)).to_be_visible()
    assert table.evaluate(
        "table => table.parentElement.scrollWidth <= table.parentElement.clientWidth + 1"
    ), "[alerts-period-no-horizontal-scroll]"
    labels = table.get_by_role("row").last.locator(".alert-rule-label")
    expect(labels).to_have_count(6)
    for label in labels.all():
        expect(label).to_be_visible()
    expect(table.locator("progress")).to_have_attribute("data-reached", "true")
    assert table.evaluate("""table => {
        const calls = table.querySelector(".alert-calls").getBoundingClientRect();
        const action = table.querySelector(".alert-rule-action").getBoundingClientRect();
        return innerWidth > 1000 ? calls.right < action.left : calls.bottom < action.top;
    }"""), "[alert-window-pair]"
    capture(provider, "alert-utc-stop", "停止中の個別上限だけにサーバー基準のUTC解除予定を示す")

    api.put("/api/alerts", headers=owner, json={**rule, "stop": False}).raise_for_status()
    assert api.get(path, headers=token).status_code == 200
    assert api.get(path, headers=token).status_code == 200
    provider.reload()
    action = table.locator("td.alert-rule-action")
    action_label = action.locator(":scope > span:not(.alert-rule-label)")
    expect(action_label).to_be_visible(timeout=30_000)
    expect(action_label).to_have_text("通知")
    expect(action.get_by_text("この期間の上限到達通知を記録しました。", exact=True)).to_be_visible()
    expect(action.get_by_text("到達時の呼び出しの実応答：HTTP 200", exact=True)).to_be_visible()
    expect(
        action.get_by_text("このプロジェクト別期間上限による HTTP 429 を確認しました。", exact=True)
    ).to_have_count(0)
    notify = api.get("/api/alerts", headers=owner).raise_for_status().json()[0]
    assert notify["stop"] is False and notify["calls"] == 2
    assert notify["observation"] == {
        "threshold_notice_recorded": True,
        "threshold_response_status": 200,
        "project_period_rejection_observed": False,
    }
    assert api.get("/api/alerts", headers=consumer).raise_for_status().json()[0]["observation"] is None
    expect(table.get_by_role("cell", name="2件", exact=True)).to_be_visible()
    expect(rollover, "[alerts-notify-no-stop] 通知のみは解除予定を表示しない").to_have_count(0)
    capture(provider, "alert-utc-notify", "上限以上でも通知のみでは停止の解除予定を表示しない")

    api.put(
        url + "/traffic-limits/sandbox", headers=owner, json={"rate": 1, "burst": 1}
    ).raise_for_status()
    with ThreadPoolExecutor(max_workers=2) as workers:
        responses = list(workers.map(lambda _: api.get(path, headers=token), range(2)))
    assert sorted(result.status_code for result in responses) == [200, 429]
    shared = next(result for result in responses if result.status_code == 429)
    assert shared.headers["Retry-After"] == "1"
    after_reset = api.get("/api/alerts", headers=owner).raise_for_status().json()[0]["observation"]
    assert after_reset is not None and not after_reset["project_period_rejection_observed"]

    browser = provider.context.browser
    assert browser is not None
    user = browser.new_page(viewport=viewport)
    try:
        open_portal(api, user, "利用チーム")
        user.get_by_label("表示モード").select_option(mode)
        expect(user.locator("html")).to_have_attribute("data-mode", mode)
        for response, label, name in (
            (stopped, "プロジェクト別の期間上限", "alert-history-project-limit"),
            (shared, "商品・環境の共有送信枠", "alert-history-shared-limit"),
        ):
            key = response.headers["X-Request-Id"]
            navigate(user, "アクセスログ")
            user.get_by_role("link", name=key, exact=True).click()
            detail = user.get_by_role("table", name="呼び出しの詳細", exact=True)
            expect(detail).to_contain_text(key)
            expect(detail.get_by_role("row").filter(has_text="制限の種類")).to_contain_text(label)
            capture(user, name, f"同じ呼び出しIDの429履歴で「{label}」と区別する")
    finally:
        user.close()


VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で提供者が本番用のUTC日次上限を設定する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で提供者が本番用のUTC日次上限を設定する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で提供者が本番用のUTC日次上限を設定する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で提供者が本番用のUTC日次上限を設定する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で提供者が本番用のUTC日次上限を設定する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で提供者が本番用のUTC日次上限を設定する。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "mode"), VIEWS)
def test_provider_sets_daily_project_limit_from_alert_form(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """提供者が本番の共同利用だけを対象に、UTCの日次上限と通知・停止を保存する。"""
    api, page, _ = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    title = "合成倉庫在庫"
    product, asset = publish(api, owner, {**FORM, "name": title})
    applied = (
        api.post(
            product + "/requests",
            headers=user,
            json={
                "project": "finance",
                "environment": "production",
                "personal": False,
                "reason": "倉庫の棚卸し",
            },
        )
        .raise_for_status()
        .json()
    )
    approved_right = (
        api.post(
            "/api/requests/" + applied["id"],
            headers=owner,
            json={"action": "approve", "reason": "棚卸しだけに使用", "revision": applied["revision"]},
        )
        .raise_for_status()
        .json()
    )
    assert approved_right["status"] == "approved" and not approved_right["subject"]

    assert api.get("/api/alerts", headers=owner).raise_for_status().json() == []
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "アラート")
    page.get_by_role("link", name="利用件数のアラートを設定", exact=True).click()
    target = page.get_by_label("対象の利用申請", exact=True)
    option = target.locator("option").filter(has_text=title).filter(has_text="本番")
    expect(option).to_have_count(1)
    selected = option.get_attribute("value")
    assert selected == f"{asset['id']}/finance/production"
    target.select_option(selected)
    period = page.get_by_label("集計期間", exact=True)
    threshold = page.get_by_label("しきい値（件）", exact=True)
    action = page.get_by_label("到達時の動作", exact=True)
    period.select_option("1440")
    threshold.fill("1000")
    action.select_option("stop")
    expect(period).to_have_value("1440")
    expect(threshold).to_have_value("1000")
    expect(action).to_have_value("stop")
    expect(page.get_by_text("UTCの固定区間で集計します。", exact=False)).to_be_visible()
    expect(page.get_by_text("設定を保存するとカウンターをリセットします。", exact=False)).to_be_visible()
    capture_scene(request.node, page, 448, 0, "provider", threshold)
    capture_image(
        request.node,
        f"daily-limit/{width}-{mode}",
        page,
        "daily-project-limit",
        "本番の共有申請にUTCの日次1,000件と通知・停止を指定",
    )
    with page.expect_response(
        lambda response: (
            response.request.method == "PUT" and urlsplit(response.url).path == "/api/alerts"
        )
    ) as updated:
        page.get_by_role("button", name="ルールを保存", exact=True).press("Enter")
    assert updated.value.ok
    expected = {
        "asset_id": asset["id"],
        "project": "finance",
        "environment": "production",
        "minutes": 1440,
        "threshold": 1000,
        "stop": True,
        "enabled": True,
    }
    assert updated.value.request.post_data_json == expected
    expect(page.get_by_text("アラート設定を保存しました", exact=True)).to_be_visible()
    page.reload()
    row = page.get_by_role("table", name="設定済みのルール").get_by_role("row").filter(has_text=title)
    expect(row).to_have_count(1)
    for text in ("本番", "1440分", "1000件", "通知と停止"):
        expect(row.get_by_text(text, exact=True)).to_be_visible()
    saved = api.get("/api/alerts", headers=owner).raise_for_status().json()
    assert len(saved) == 1
    assert {key: saved[0][key] for key in expected} == expected
