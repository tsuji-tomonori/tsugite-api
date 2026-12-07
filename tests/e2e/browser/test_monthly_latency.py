"""メトリクス画面で選択した月・環境の集計結果を確認する。"""

from datetime import UTC, datetime

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers, invocation_headers
from tests.support.catalog_journey import open_guide_action

__all__ = ["portal_session"]


def test_monthly_latency_view(portal_session: PortalSession) -> None:
    """運用担当が検証環境の実呼び出し1件と本番環境の0件を選んで照合する。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    _, _, path = approved(api, owner, user)
    api.get(path, headers=invocation_headers(api, user)).raise_for_status()
    open_portal(api, page, "管理者")
    open_guide_action(page, "呼び出し結果から調べる時間帯を選び、ログを確認する", "メトリクス")
    section = page.locator("section.box").filter(has=page.get_by_role("heading", name="月間p95応答時間"))
    month = datetime.now(UTC).strftime("%Y-%m")
    section.get_by_label("対象月").fill(month)
    section.get_by_label("提供環境").select_option("sandbox")
    page.locator("summary").filter(has_text="検索条件").click()
    with page.expect_response(lambda res: "/api/metrics?" in res.url):
        page.get_by_role("button", name="条件を適用").click()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(section.get_by_label("提供環境")).to_have_value("sandbox")
    with page.expect_response(lambda res: "/api/metrics/monthly?" in res.url) as response:
        section.get_by_role("button", name="月間p95を集計").click()
    data = response.value.json()
    assert data["month"] == month and data["environment"] == "sandbox" and data["calls"] == 1
    expect(section).to_contain_text(f"月間p95 {data['p95_ms']} ms　対象 1件")
    capture(section, "monthly-latency", "検証環境の応答時間と集計件数")
    section.get_by_label("提供環境").select_option("production")
    section.get_by_role("button", name="月間p95を集計").click()
    expect(section).to_contain_text("月間p95 該当なし　対象 0件")
