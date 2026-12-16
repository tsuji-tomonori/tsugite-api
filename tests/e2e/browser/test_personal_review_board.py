"""タスクボードが本人の最終判断を途中段階・自動承認と区別することを確かめる。"""

import re

from httpx import Client
from playwright.sync_api import Page, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def open_review_board(api: Client, page: Page, role: str) -> None:
    """指定した利用者でログインし、履歴を含むタスクボードを開く。"""
    open_portal(api, page, role)
    navigate(page, "自分の対応待ち")
    page.get_by_label("審査タスクの表示").select_option("all")


def decide_review(page: Page, name: str, reason: str, operation: str) -> None:
    """利用申請1件を開いて手動判断を保存する。"""
    pending = page.get_by_role("region", name="要対応", exact=True)
    pending.get_by_role("button", name=re.compile("利用承認依頼.*" + re.escape(name))).click()
    detail = page.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_role("heading", name=name, exact=True)).to_be_visible()
    detail.get_by_label("判断理由").fill(reason)
    if operation == "却下":
        page.once("dialog", lambda confirmation: confirmation.accept(reason))
    with page.expect_response(
        lambda reply: reply.request.method == "POST" and "/api/requests/" in reply.url
    ) as response:
        detail.get_by_role("button", name=operation, exact=True).click()
    assert response.value.ok
    expect(page).to_have_url(re.compile(r"/#/tasks(?:\?.*)?$"))
    expect(detail).to_have_count(0)


def test_personal_review_board(portal_session: PortalSession) -> None:
    """中間承認と本人の最終承認・却下を別に表示し、他人の判断・自動承認・掲載操作は載せない。"""
    api, admin_page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    records = (
        ("期間別在庫", "period-stock", {"route": "custom", "steps": ["admin", "provider"]}),
        ("拠点別在庫", "site-stock", {"route": "custom", "steps": ["provider"]}),
        ("公開在庫", "public-stock", {"route": "auto"}),
    )
    for name, slug, offer in records:
        url, _ = publish(api, owner, {**FORM, "name": name, "slug": slug, "offers": {"sandbox": offer}})
        result = api.post(
            url + "/requests",
            headers=user,
            json={"environment": "sandbox", "project": "finance", "reason": "棚卸のため"},
        ).raise_for_status()
        assert result.json()["status"] == ("approved" if offer["route"] == "auto" else "pending")

    open_review_board(api, admin_page, "管理者")
    decide_review(admin_page, "期間別在庫", "申請先を確認した", "この段階を承認")
    intermediate = admin_page.get_by_role("region", name="途中段階の判断履歴")
    admin_final = admin_page.get_by_role("region", name="完了", exact=True)
    expect(
        intermediate.get_by_role("button", name=re.compile("期間別在庫")), "[review-board-intermediate]"
    ).to_have_count(1)
    expect(admin_final.get_by_role("button", name=re.compile("利用承認依頼"))).to_have_count(0)
    capture(admin_page, "intermediate-review", "管理者が実行した途中の判断と公開審査の完了を区別")

    browser = admin_page.context.browser
    assert browser is not None
    provider, consumer = browser.new_page(), browser.new_page()
    try:
        open_review_board(api, provider, "提供チーム")
        decide_review(provider, "期間別在庫", "利用目的を確認した", "この段階を承認")
        decide_review(provider, "拠点別在庫", "対象の申請先が異なる", "却下")
        finished = provider.get_by_role("region", name="完了", exact=True)
        expect(finished.get_by_role("button"), "[review-board-personal-finals]").to_have_count(2)
        approved = finished.get_by_role("button", name=re.compile("期間別在庫.*承認"))
        rejected = finished.get_by_role("button", name=re.compile("拠点別在庫.*却下"))
        expect(approved).to_have_count(1)
        expect(rejected).to_have_count(1)
        expect(provider.get_by_role("region", name="途中段階の判断履歴")).to_have_count(0)
        capture(provider, "personal-final-reviews", "提供者の最終承認と却下だけを自分の完了列に表示")
        approved.click()
        detail = provider.get_by_role("region", name="タスク詳細")
        expect(detail).to_contain_text("利用目的を確認した")
        provider.get_by_role("link", name="タスクボードへ戻る").click()
        rejected.click()
        expect(detail).to_contain_text("対象の申請先が異なる")

        admin_page.reload()
        expect(intermediate.get_by_role("button", name=re.compile("期間別在庫"))).to_have_count(1)
        expect(admin_final.get_by_role("button", name=re.compile("利用承認依頼"))).to_have_count(0)
        open_review_board(api, consumer, "利用チーム")
        expect(consumer.get_by_role("region", name="完了", exact=True)).to_have_count(0)
        expect(consumer.get_by_role("region", name="途中段階の判断履歴")).to_have_count(0)
        capture(
            consumer, "automatic-review-not-personal", "自動承認と他者の判断は利用者の完了列に入らない"
        )
    finally:
        provider.close()
        consumer.close()
