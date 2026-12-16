"""提供者が画面で利用件数ルールと共有送信枠を設定できることを確認する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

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
