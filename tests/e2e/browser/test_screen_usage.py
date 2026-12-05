"""ブラウザーで観測した画面別通信と生成設計書の候補を照合する。"""

from urllib.parse import urlsplit

from playwright.sync_api import expect

from packages.tools.design.generate import catalog
from packages.tools.design.screen_usage import screen_usage
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_observed_screen_usage(portal_session: PortalSession) -> None:
    """申請・監査画面で実際に取得したAPIが、共通または画面別の静的候補に含まれる。"""
    api, page, capture = portal_session
    _, routes = catalog(True)
    _, candidates, _, _ = screen_usage(routes)
    observed = set()

    def observe(request):
        screen = urlsplit(request.frame.url).fragment.removeprefix("/").partition("?")[0]
        path = urlsplit(request.url).path
        if screen in {"mine", "audit-logs"} and path.startswith("/api/"):
            observed.add((screen, path, request.method))

    page.on("request", observe)
    open_portal(api, page, "監査担当")
    navigate(page, "自分の申請")
    expect(page.get_by_text("申請はありません。", exact=True)).to_be_visible()
    navigate(page, "監査履歴")
    expect(page.get_by_text("条件に一致するアクセスログはありません。", exact=True)).to_be_visible()
    capture(page, "observed-audit", "監査履歴一覧の初期読込")
    assert ("mine", "/api/requests", "GET") in observed
    assert ("audit-logs", "/api/access-logs", "GET") in observed
    for screen, path, method in observed:
        allowed = candidates[screen] | candidates["ログイン後の共通操作"]
        assert any(
            m == method and route.path_regex.fullmatch(path)
            for (template, m), (route, _) in routes.items()
            if (template, m) in allowed
        ), (screen, method, path)
