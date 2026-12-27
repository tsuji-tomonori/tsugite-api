"""チャットの案内を役割の異なる二つの画面で確認する。"""

from playwright.sync_api import Locator, Page, expect

from packages.frontend.src.web_app.content.guide_content import BY_ID
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session

__all__ = ["portal_session"]


def test_chat_shows_guidance_for_current_role(portal_session: PortalSession) -> None:
    """利用者には招待の手順を出さず、管理者は同じ質問から手順と原本を読める。"""
    api, consumer, capture = portal_session
    browser = consumer.context.browser
    assert browser is not None
    admin = browser.new_page(viewport=consumer.viewport_size)
    guide = BY_ID["member"]
    question = "新入社員を招待する手順を教えて"

    for page, role in ((consumer, "利用チーム"), (admin, "管理者")):
        open_portal(api, page, role)
        page.get_by_role("link", name="チャットで質問する", exact=True).click()
        page.get_by_label("質問", exact=True).fill(question)
        page.get_by_role("button", name="質問を送信", exact=True).click()

    def turn(page: Page) -> Locator:
        return (
            page.get_by_role("log", name="会話").locator("article.chat-turn").filter(has_text=question)
        )

    requester_turn = turn(consumer)
    expect(requester_turn.get_by_role("button", name="この質問を運営に送信")).to_be_visible()
    expect(requester_turn.get_by_text(guide.title, exact=True)).to_have_count(0)
    capture(consumer, "chat-role-consumer", "利用者の質問では管理者の招待手順を案内しない")

    source = turn(admin).locator("details.chat-source").filter(has_text=guide.title)
    expect(source.locator("ol > li"), "[chat-shows-role-guide-steps]").to_have_text(list(guide.steps))
    link = source.get_by_role("link", name="ガイドで確認", exact=True)
    expect(link).to_have_attribute("href", "#/guide/member")
    capture(admin, "chat-role-admin", "管理者の同じ質問では原本の招待手順を表示")
    link.click()
    expect(admin.get_by_role("heading", name=guide.title, exact=True)).to_be_visible()
    admin.close()
