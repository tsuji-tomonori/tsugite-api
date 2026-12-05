"""ブラウザーで観測した画面別通信と生成設計書の候補を照合する。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate
from tests.support.screen_traffic import classify

__all__ = ["portal_session"]


def test_observed_screen_usage(portal_session: PortalSession) -> None:
    """申請・監査画面で実際に取得したAPIが、共通または画面別の静的候補に含まれる。"""
    api, page, capture = portal_session
    observed = set()

    def observe(request):
        if (row := classify(page.url, request)) and row[0] in {"mine", "audit-logs"}:
            observed.add(row)

    page.on("request", observe)
    open_portal(api, page, "監査担当")
    navigate(page, "自分の申請")
    expect(page.get_by_text("申請はありません。", exact=True)).to_be_visible()
    navigate(page, "監査履歴")
    expect(page.get_by_text("条件に一致するアクセスログはありません。", exact=True)).to_be_visible()
    capture(page, "observed-audit", "監査履歴一覧の初期読込")
    for screen, path in (("mine", "/api/requests"), ("audit-logs", "/api/access-logs")):
        assert any(row[:3] == (screen, "GET", path) for row in observed)
    assert all(kind in {"画面の候補", "共通の候補"} for _, _, _, kind in observed), observed
