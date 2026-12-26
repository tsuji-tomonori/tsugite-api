"""相談履歴から会話を読み直し、質問を送り直さずに編集を続ける。"""

from urllib.parse import urlsplit

from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session

__all__ = ["portal_session"]


def test_chat_conversation_index(portal_session: PortalSession) -> None:
    """幅を切り替えても履歴から質問へ移り、回答の到着後も同じ位置と下書きを保つ。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": 1440, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("link", name="チャットでAPIを探す", exact=True).press("Enter")
    log = page.get_by_role("log", name="会話", exact=True)
    field = page.get_by_label("質問", exact=True)
    index = page.get_by_role("navigation", name="相談履歴", exact=True)
    expect(index).to_have_count(0)
    sent: list[str] = []
    page.on(
        "request",
        lambda req: (
            sent.append(req.post_data_json["question"])
            if req.method == "POST" and urlsplit(req.url).path == "/api/chat"
            else None
        ),
    )
    questions = (
        "APIキーを発行する手順を教えて",
        "月面の走行距離を取るAPIを探して",
        "在庫を確認できるAPIを探して",
    )
    field.fill(questions[0])
    page.locator("#chat-help-button").press("Enter")
    expect(page.locator("#chat-help")).to_be_visible()
    expect(page.locator("#chat-find")).to_be_hidden()
    expect(field).to_have_value(questions[0])
    page.locator("#chat-find-button").press("Enter")
    expect(page.locator("#chat-find")).to_be_visible()
    expect(page.locator("#chat-help")).to_be_hidden()
    expect(field, "[chat-topic-draft]").to_have_value(questions[0])
    assert not sent
    for number, question in enumerate(questions[:2], 1):
        field.fill(question)
        field.press("Enter")
        turn = log.get_by_role("article", name=f"質問 {number}", exact=True)
        expect(turn).to_be_visible()
        expect(turn.get_by_role("status")).to_have_count(0)
    expect(index, "[chat-conversation-index]").to_be_visible()
    prev = index.get_by_role("button", name=f"1. {questions[0]}", exact=True)
    latest = index.get_by_role("button", name=f"2. {questions[1]}", exact=True)
    assert prev.locator(".chat-index-label").evaluate(
        """label => {
            const left = label.getBoundingClientRect().left;
            const button = label.parentElement.getBoundingClientRect();
            return left >= button.left + 4 && label.scrollWidth >= label.clientWidth;
        }"""
    ), "[chat-index-readable-start] 履歴の先頭の番号と文頭を切らない"
    first = log.get_by_role("article", name="質問 1", exact=True)
    second = log.get_by_role("article", name="質問 2", exact=True)

    def index_in_order(*, wide: bool) -> bool:
        """ページのスクロールをまたがず、同じ描画時点で相談履歴と会話の配置を比べる。"""
        return index.evaluate(
            """(node, wide) => {
                const log = node.parentElement.querySelector(":scope > .chat-conversation > [role=log]");
                const rail = node.getBoundingClientRect();
                const chat = log?.getBoundingClientRect();
                return Boolean(chat && rail.width && rail.height && chat.width && chat.height &&
                    (wide ? rail.right < chat.left : rail.bottom <= chat.top));
            }""",
            wide,
        )

    assert index_in_order(wide=True), "[chat-index-desktop-order] 広い画面では相談履歴を会話の左に置く"
    latest.press("Enter")
    expect(second).to_be_focused()
    held: list[Route] = []
    page.route("**/api/chat", lambda route: held.append(route), times=1)
    field.fill(questions[2])
    field.press("Enter")
    expect(log.get_by_role("status")).to_have_text("回答を準備しています…")
    field.fill("まだ送っていない質問")
    url = page.url
    prev.press("Enter")
    expect(first, "[chat-index-focus]").to_be_focused()
    expect(field).to_have_value("まだ送っていない質問")

    def gap() -> float:
        return first.evaluate(
            "el => Math.abs(el.getBoundingClientRect().top - el.parentElement.getBoundingClientRect().top)"
        )

    assert gap() <= 3
    capture(page, "chat-conversation-desktop", "相談履歴から待機中に過去の質問へ移る")
    held[0].continue_()
    expect(log.get_by_role("status")).to_have_count(0)
    assert log.evaluate("el => el.scrollHeight > el.clientHeight")
    assert first.evaluate("el => el === document.activeElement") and gap() <= 3, (
        "[chat-index-keeps-position] 新しい回答が届いても読み直している位置とフォーカスを保つ"
    )
    assert page.url == url and sent == list(questions)
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_label("表示モード").select_option("dark")
    expect(page.locator("html")).to_have_attribute("data-mode", "dark")
    assert index_in_order(wide=False), "[chat-index-mobile-order] 狭い画面では相談履歴を会話より上に置く"
    prev.press("Enter")
    expect(first).to_be_focused()
    expect(field).to_have_value("まだ送っていない質問")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(page, "chat-conversation-mobile", "狭幅でも相談履歴の選択で同じ質問と入力に戻る")
