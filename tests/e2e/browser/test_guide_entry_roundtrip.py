"""ガイドを目次や検索から開き、操作条件と対象画面を往復できることを検証する。"""

from urllib.parse import urlsplit

from playwright.sync_api import Request, expect

from packages.frontend.src.web_app.content.guide_content import BY_ID
from tests.e2e.browser.test_personal_review_board import tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_guide_entry_roundtrip(portal_session: PortalSession) -> None:
    """目次と検索からAPIキー記事へ入り、操作条件と対象画面から元の記事に戻れる。"""
    api, page, capture = portal_session
    base = str(api.base_url).rstrip("/")
    article = base + "/#/guide/credential"
    title = BY_ID["credential"].title
    heading = page.get_by_role("heading", level=1, name=title, exact=True)
    page.set_viewport_size({"width": 390, "height": 844})
    open_portal(api, page, "利用チーム")
    writes: list[str] = []
    videos: list[str] = []

    def remember_write(request: Request) -> None:
        """業務APIへの書き込みを区別する。"""
        path = urlsplit(request.url).path
        if path.startswith("/api/guide-videos"):
            videos.append(path)
        if path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            writes.append(f"{request.method} {path}")

    page.on("request", remember_write)
    navigate(page, "使い方ガイド")
    toc = page.locator("#guide-grid").get_by_role("link", name=title, exact=True)
    tab_to(page, toc)
    page.keyboard.press("Enter")
    expect(page).to_have_url(article)
    expect(heading).to_be_visible()
    capture(heading, "article-from-index", "目次から開いたAPIキー記事")

    reference = page.get_by_role("link", name="役割別の操作条件と結果を読む", exact=True)
    tab_to(page, reference)
    page.keyboard.press("Enter")
    expect(page).to_have_url(base + "/guide-reference/credential.html")
    expect(heading).to_be_visible()
    duration = page.locator("#REQ-011-AC-01")
    expect(duration).to_contain_text("有効期間は最長60分、標準の更新開始は45分経過後")
    capture(duration, "article-operation-condition", "生成した操作条件に有効期間と更新開始を表示する")
    back = page.get_by_role("link", name="操作ガイドに戻る", exact=True)
    tab_to(page, back)
    # 操作条件は独立したHTMLのため、戻るとポータルが再起動し、利用者情報を再取得する。
    with page.expect_response(base + "/api/me") as restored:
        page.keyboard.press("Enter")
        expect(page, "[guide-reference-return-to-article]").to_have_url(article)
    assert restored.value.ok
    expect(heading).to_be_visible()
    capture(heading, "article-back-from-reference", "操作条件の戻るリンクで元の記事へ戻る")

    entry = page.get_by_role("button", name="「APIキー」を開く", exact=True)
    tab_to(page, entry)
    page.keyboard.press("Enter")
    expect(page).to_have_url(base + "/#/keys")
    keys = page.get_by_role("heading", level=1, name="APIキー", exact=True)
    expect(keys).to_be_visible()
    capture(keys, "actual-key-screen", "記事の案内から実際のAPIキー一覧に移動した")
    page.go_back()
    expect(page).to_have_url(article)
    expect(heading).to_be_visible()
    navigate(page, "APIカタログ")
    expect(page).to_have_url(base + "/#/catalog")
    field = page.get_by_label("画面・API・マニュアルを検索", exact=True)
    tab_to(page, field)
    page.keyboard.insert_text("夜間バッチ")
    choice = page.locator('#global-suggestions a[href="#/guide/credential"]')
    expect(choice).to_contain_text(title)
    page.keyboard.press("ArrowDown")
    expect(choice).to_be_focused()
    capture(choice, "article-search-choice", "横断検索の対象記事を選ぶ")
    page.keyboard.press("Enter")
    expect(page).to_have_url(article)
    expect(heading).to_be_visible()
    assert writes == []
    assert videos == [], "記事の往復では動画や索引を先読みしません"
