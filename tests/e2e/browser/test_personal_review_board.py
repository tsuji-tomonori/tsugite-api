"""タスクボードが本人の最終判断を途中段階・自動承認と区別することを確かめる。"""

import re
from collections.abc import Callable
from urllib.parse import urlsplit

from httpx import Client
from playwright.sync_api import Locator, Page, Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def tab_to(page: Page, target: Locator) -> None:
    """対象に直接フォーカスを当てず、Tabキーで到達する。"""
    expect(target).to_be_visible()
    for _ in range(80):
        if target.evaluate("(element) => element === document.activeElement"):
            return
        page.keyboard.press("Tab")
    expect(target, "[task-review-keyboard-focus]").to_be_focused()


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
    finish_review(page, detail, reason, operation)


def finish_review(page: Page, detail: Locator, reason: str, operation: str) -> None:
    """現在のタスクで判断を確定し、最新の一覧へ戻る。"""
    if operation == "却下":
        page.once("dialog", lambda confirmation: confirmation.accept(reason))
    else:
        page.once("dialog", lambda confirmation: confirmation.accept())
    with page.expect_response(
        lambda reply: reply.request.method == "POST" and "/api/requests/" in reply.url
    ) as response:
        detail.get_by_role("button", name=operation, exact=True).click()
    assert response.value.ok
    expect(page).to_have_url(re.compile(r"/#/tasks(?:\?.*)?$"))
    expect(detail).to_have_count(0)


def cancel_rejection(
    page: Page,
    capture: Callable[[Page | Locator, str, str], None],
    pending: Callable[[], bool],
) -> None:
    """却下を中止しても同じ詳細にとどまり、入力とフォーカスを保って送信しない。"""
    name, reason = "拠点別在庫", "対象の申請先が異なる"
    page.get_by_role("region", name="要対応", exact=True).get_by_role(
        "button", name=re.compile("利用承認依頼.*" + name)
    ).click()
    detail = page.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_role("heading", name=name, exact=True)).to_be_visible()
    location = page.url
    expect(page).to_have_url(re.compile(r"/#/tasks/REV-"))
    field = detail.get_by_label("判断理由")
    reject = detail.get_by_role("button", name="却下", exact=True)
    mode = page.get_by_label("表示モード")
    old_mode, old_viewport = mode.input_value(), page.viewport_size
    assert old_viewport is not None
    submits: list[str] = []

    def observed(request: Request) -> None:
        if request.method == "POST" and "/api/requests/" in request.url:
            submits.append(request.url)

    page.on("request", observed)
    for width, theme in ((390, "dark"), (1440, "light")):
        page.set_viewport_size({"width": width, "height": 844})
        mode.select_option(theme)
        expect(page.locator("html")).to_have_attribute("data-mode", theme)
        field.fill(reason)
        page.once("dialog", lambda dialog: dialog.dismiss())
        with page.expect_event("dialog") as result:
            reject.press("Enter")
        assert name in result.value.message and "却下" in result.value.message
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        expect(page).to_have_url(location)
        expect(field).to_have_value(reason)
        expect(reject).to_be_focused()
        assert not submits and pending(), "[task-reject-cancel-no-write]"
        capture(page, f"review-reject-cancel-{width}", "却下の取消後も判断理由と審査中の詳細を保持")
    page.remove_listener("request", observed)
    page.set_viewport_size(old_viewport)
    mode.select_option(old_mode)
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(page).to_have_url(location)
    expect(field).to_have_value(reason)
    finish_review(page, detail, reason, "却下")


def test_personal_review_board(portal_session: PortalSession) -> None:
    """中間承認と本人の最終承認・却下を別に表示し、他人の判断・自動承認・掲載操作は載せない。"""
    api, admin_page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    records = (
        ("期間別在庫", "period-stock", {"route": "custom", "steps": ["admin", "provider"]}),
        ("拠点別在庫", "site-stock", {"route": "custom", "steps": ["provider"]}),
        ("公開在庫", "public-stock", {"route": "auto"}),
    )
    application_ids: dict[str, str] = {}
    for name, slug, offer in records:
        url, _ = publish(api, owner, {**FORM, "name": name, "slug": slug, "offers": {"sandbox": offer}})
        result = api.post(
            url + "/requests",
            headers=user,
            json={"environment": "sandbox", "project": "finance", "reason": "棚卸のため"},
        ).raise_for_status()
        assert result.json()["status"] == ("approved" if offer["route"] == "auto" else "pending")
        application_ids[name] = result.json()["id"]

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
        provider.set_viewport_size({"width": 390, "height": 844})
        mode = provider.get_by_label("表示モード")
        mode.select_option("dark")
        expect(provider.locator("html")).to_have_attribute("data-mode", "dark")
        pending = provider.get_by_role("region", name="要対応", exact=True)
        count = provider.locator('[id="task-filter-要対応"] .task-count')
        expect(count).to_have_text("2件")
        period = pending.get_by_role("button", name=re.compile("利用承認依頼.*期間別在庫"))
        remaining = pending.get_by_role("button", name=re.compile("利用承認依頼.*拠点別在庫"))
        expect(period.locator(".task-owner")).to_contain_text("第2段階")
        expect(remaining).to_have_count(1)
        tab_to(provider, period)
        provider.keyboard.press("Enter")
        detail = provider.get_by_role("region", name="タスク詳細")
        expect(detail.get_by_role("heading", name="期間別在庫", exact=True)).to_be_visible()
        expect(detail.get_by_text("第2段階　提供プロジェクトのメンバー", exact=True)).to_be_visible()
        expect(
            detail.get_by_text("受付番号 " + application_ids["期間別在庫"], exact=True)
        ).to_be_visible()
        reason = "利用目的を確認した"
        field = detail.get_by_label("判断理由")
        tab_to(provider, field)
        provider.keyboard.insert_text(reason)
        expect(field).to_have_value(reason)
        approve = detail.get_by_role("button", name="この段階を承認", exact=True)
        tab_to(provider, approve)
        capture(approve, "keyboard-review-confirm", "Tabで最終承認に到達し、確定直前のフォーカスを確認")
        target = "/api/requests/" + application_ids["期間別在庫"]
        decisions: list[str] = []

        def record_decision(outgoing: Request) -> None:
            path = urlsplit(outgoing.url).path
            if outgoing.method == "POST" and path.startswith("/api/requests/"):
                decisions.append(path)

        provider.on("request", record_decision)
        provider.once("dialog", lambda confirmation: confirmation.accept())
        with (
            provider.expect_event("dialog") as confirmation,
            provider.expect_response(
                lambda reply: (
                    reply.request.method == "POST"
                    and reply.url.endswith("/api/requests/" + application_ids["期間別在庫"])
                )
            ) as response,
        ):
            provider.keyboard.press("Enter")
        assert "期間別在庫" in confirmation.value.message and reason in confirmation.value.message
        assert response.value.ok and response.value.json()["status"] == "approved"
        expect(detail).to_have_count(0)
        expect(period).to_have_count(0)
        expect(remaining).to_have_count(1)
        expect(count).to_have_text("1件")
        completed = provider.get_by_role("region", name="完了", exact=True).get_by_role(
            "button", name=re.compile("期間別在庫.*承認")
        )
        expect(completed).to_have_count(1)
        tab_to(provider, completed)
        capture(completed, "keyboard-review-complete", "キーボードで当該受付の完了カードに到達")
        provider.keyboard.press("Enter")
        expect(provider).to_have_url(re.compile(r"/#/tasks/REV-[a-f0-9]+$"))
        expect(detail.get_by_role("heading", name="期間別在庫", exact=True)).to_be_visible()
        expect(detail).to_contain_text(reason)
        tab_to(provider, provider.get_by_role("link", name="タスクボードへ戻る"))
        provider.keyboard.press("Enter")
        expect(detail).to_have_count(0)
        expect(completed, "[task-review-completed-return-focus]").to_be_focused()
        assert decisions == [target], "[task-review-keyboard-one-request]"
        provider.remove_listener("request", record_decision)
        mode.select_option("light")
        provider.set_viewport_size({"width": 1280, "height": 900})

        def site_request_is_pending() -> bool:
            rows = api.get("/api/requests", headers=user).raise_for_status().json()
            return any(
                row["id"] == application_ids["拠点別在庫"] and row["status"] == "pending" for row in rows
            )

        cancel_rejection(provider, capture, site_request_is_pending)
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


def test_stale_review_refreshes_the_task_board(portal_session: PortalSession) -> None:
    """別画面で判断が先に確定したとき、古い審査詳細から再度承認せず最新の判断を表示する。"""
    api, stale, capture = portal_session
    owner, applicant = (headers(api, role) for role in ("provider", "consumer"))
    name = "棚卸時の在庫"
    asset, _ = publish(
        api,
        owner,
        {
            **FORM,
            "name": name,
            "slug": "inventory-review",
            "offers": {"sandbox": {"route": "custom", "steps": ["provider"]}},
        },
    )
    application = (
        api.post(
            asset + "/requests",
            headers=applicant,
            json={"environment": "sandbox", "project": "finance", "reason": "在庫を照会したい"},
        )
        .raise_for_status()
        .json()
    )
    assert application["status"] == "pending"
    request_id = application["id"]
    winner_reason = "先に確認した利用目的"
    stale_reason = "古い画面で入力した理由"

    stale.set_viewport_size({"width": 390, "height": 844})
    open_review_board(api, stale, "提供チーム")
    stale.get_by_label("表示モード").select_option("dark")
    expect(stale.locator("html")).to_have_attribute("data-mode", "dark")
    pending = stale.get_by_role("region", name="要対応", exact=True)
    pending.get_by_role("button", name=re.compile("利用承認依頼.*" + name)).click()
    detail = stale.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_text("受付番号 " + request_id, exact=True)).to_be_visible()
    detail_location = stale.url.split("/access/", 1)[0]
    detail.get_by_label("判断理由").fill(stale_reason)
    browser = stale.context.browser
    assert browser is not None
    winner = browser.new_page()
    try:
        open_review_board(api, winner, "提供チーム")
        decide_review(winner, name, winner_reason, "この段階を承認")
    finally:
        winner.close()

    capture(stale, "stale-approval-before", "別画面で確定済みの申請を開いたままのタスク詳細")
    stale.once("dialog", lambda confirmation: confirmation.accept())
    with stale.expect_response(
        lambda reply: (
            reply.request.method == "POST" and reply.url.endswith("/api/requests/" + request_id)
        )
    ) as response:
        detail.get_by_role("button", name="この段階を承認", exact=True).press("Enter")
    assert response.value.status == 409
    expect(stale, "[stale-review-refresh]").to_have_url(re.compile(r"/#/tasks(?:\?.*)?$"))
    expect(detail).to_have_count(0)
    expect(
        stale.get_by_text(re.compile("最新のタスクを表示しました。")), "[stale-review-refresh]"
    ).to_be_visible()
    expect(stale.get_by_text("申請状態を更新しました", exact=True)).to_have_count(0)
    expect(pending.get_by_role("button", name=re.compile(name))).to_have_count(0)
    completed = stale.get_by_role("region", name="完了", exact=True).get_by_role(
        "button", name=re.compile(name + ".*承認")
    )
    expect(completed).to_have_count(1)
    capture(stale, "stale-approval-refreshed", "競合を知らせ、先に確定した申請だけが完了列にある")
    completed.click()
    expect(detail).to_contain_text(winner_reason)
    expect(detail).not_to_contain_text(stale_reason)
    expect(stale).to_have_url(detail_location)
