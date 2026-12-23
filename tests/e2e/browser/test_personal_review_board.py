"""タスクボードが本人の最終判断を途中段階・自動承認と区別することを確かめる。"""

import json
import re
from collections.abc import Callable
from urllib.parse import urlsplit

import pytest
from httpx import Client
from playwright.sync_api import Locator, Page, Request, Route, expect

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
    viewport = page.viewport_size
    if viewport and viewport["width"] >= 1100 and response.value.json()["status"] == "approved":
        expect(detail.get_by_role("region", name="最終承認の結果")).to_contain_text(reason)
        page.get_by_role("link", name="タスクボードへ戻る").press("Enter")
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

        def is_decision(url: str) -> bool:
            return urlsplit(url).path == target

        waiting: list[Route] = []

        def pause_decision(route: Route) -> None:
            waiting.append(route)

        provider.route(is_decision, pause_decision)
        provider.on("request", record_decision)
        provider.once("dialog", lambda confirmation: confirmation.accept())
        with (
            provider.expect_event("dialog") as confirmation,
            provider.expect_request(
                lambda outgoing: outgoing.method == "POST" and is_decision(outgoing.url)
            ),
        ):
            provider.keyboard.press("Enter")
        assert "期間別在庫" in confirmation.value.message and reason in confirmation.value.message
        expect(approve, "[task-review-busy-disabled]").to_be_disabled()
        expect(provider.locator("#app")).to_have_attribute("aria-busy", "true")
        provider.keyboard.press("Enter")
        provider.keyboard.press("Enter")
        expect(approve).to_be_disabled()
        assert len(waiting) == 1
        with provider.expect_response(
            lambda reply: reply.request.method == "POST" and is_decision(reply.url)
        ) as response:
            waiting.pop().continue_()
        provider.unroute(is_decision, pause_decision)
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


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で担当変更後のタスクを確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で担当変更後のタスクを確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で担当変更後のタスクを確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で担当変更後のタスクを確認する。"),
        ),
    ),
)
def test_review_handoff_refreshes_stale_detail(
    portal_session: PortalSession, width: int, theme: str
) -> None:
    """同僚に引き継いだ申請は、変更前の画面で判断を確定せず、移管後の担当を示す。"""
    api, stale, capture = portal_session
    admin, owner, applicant = (headers(api, role) for role in ("admin", "provider", "consumer"))
    colleague = (
        api.post(
            "/api/members",
            headers=admin,
            json={"email": "review-handoff@example.test", "full_name": "引継 花子", "project": "supply"},
        )
        .raise_for_status()
        .json()["subject"]
    )
    name = "引継ぎを行う在庫"
    asset, _ = publish(
        api,
        owner,
        {
            **FORM,
            "name": name,
            "slug": "handoff-stock",
            "offers": {"sandbox": {"route": "custom", "steps": ["provider"]}},
        },
    )
    application = (
        api.post(
            asset + "/requests",
            headers=applicant,
            json={"environment": "sandbox", "project": "finance", "reason": "合成在庫を照会するため"},
        )
        .raise_for_status()
        .json()
    )
    assert application["status"] == "pending"
    card_label = re.compile("利用承認依頼.*" + re.escape(name))
    stale.set_viewport_size({"width": width, "height": 844})
    open_review_board(api, stale, "提供チーム")
    stale.get_by_label("表示モード").select_option(theme)
    expect(stale.locator("html")).to_have_attribute("data-mode", theme)
    pending = stale.get_by_role("region", name="要対応", exact=True)
    pending.get_by_role("button", name=card_label).click()
    detail = stale.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_text("受付番号 " + application["id"], exact=True)).to_be_visible()
    detail.get_by_label("判断理由").fill("引継ぎ前に記入した理由")
    capture(stale, "review-handoff-before", "担当変更前の審査詳細と入力中の判断理由")

    browser = stale.context.browser
    assert browser is not None
    current = browser.new_page(viewport={"width": width, "height": 844})
    try:
        open_review_board(api, current, "提供チーム")
        current.get_by_label("表示モード").select_option(theme)
        expect(current.locator("html")).to_have_attribute("data-mode", theme)
        current.get_by_role("region", name="要対応", exact=True).get_by_role(
            "button", name=card_label
        ).click()
        current_detail = current.get_by_role("region", name="タスク詳細")
        current_detail.get_by_role("button", name="担当者を変更").click()
        assignee = current_detail.get_by_label("担当者", exact=True)
        assignee.select_option(colleague)
        save = current_detail.get_by_role("button", name="担当を保存")
        for control in (assignee, save):
            expect(control).to_be_visible()
            bounds = control.bounding_box()
            assert bounds and bounds["x"] >= -1 and bounds["x"] + bounds["width"] <= width + 1
        assert current.evaluate("document.documentElement.scrollWidth <= innerWidth")
        capture(current, "review-handoff-assignee", "担当者選択欄と保存ボタンを画面内に表示")
        with current.expect_response(
            lambda response: (
                response.request.method == "PUT"
                and urlsplit(response.url).path == "/api/task-assignment"
            )
        ) as assigned:
            save.click()
        assert assigned.value.ok and assigned.value.json()["subject"] == colleague
    finally:
        current.close()

    stale.once("dialog", lambda confirmation: confirmation.accept())
    with stale.expect_response(
        lambda response: (
            response.request.method == "POST"
            and urlsplit(response.url).path == "/api/requests/" + application["id"]
        )
    ) as decision:
        detail.get_by_role("button", name="この段階を承認", exact=True).press("Enter")
    assert decision.value.status == 409
    assert "申請状態が変わりました" in decision.value.json()["detail"]
    expect(stale, "[review-handoff-refresh]").to_have_url(re.compile(r"/#/tasks(?:\?.*)?$"))
    expect(stale.get_by_text(re.compile("最新のタスクを表示しました。"))).to_be_visible()
    expect(stale.get_by_text("申請状態を更新しました", exact=True)).to_have_count(0)
    expect(detail).to_have_count(0)
    expect(pending.get_by_role("button", name=card_label)).to_have_count(0)
    expect(
        stale.get_by_role("region", name="完了", exact=True).get_by_role("button", name=card_label)
    ).to_have_count(0)
    rows = api.get("/api/requests", headers=applicant).raise_for_status().json()
    assert next(row for row in rows if row["id"] == application["id"])["status"] == "pending"
    card = stale.get_by_role("region", name="担当中").get_by_role("button", name=card_label)
    expect(card).to_be_visible()
    card.press("Enter")
    expect(detail).to_contain_text("引継 花子")
    expect(detail.get_by_role("button", name="この段階を承認", exact=True)).to_have_count(0)
    capture(stale, "review-handoff-after", "新しい担当者と承認ボタンのない詳細を確認")

    requests = []
    stale.on(
        "request", lambda item: requests.append(item.method) if "/api/requests" in item.url else None
    )
    navigate(stale, "届いた申請")
    inbox = stale.get_by_role("table", name="届いた申請")
    item = inbox.get_by_role("row").filter(has_text=name)
    expect(item).to_have_count(1)
    expect(item).to_contain_text("finance · 検証 · 承認待ち")
    expect(item, "[inbox-read-only-assignment]").to_contain_text("判断できる担当段階がありません。")
    expect(item.get_by_role("button", name="承認", exact=True)).to_have_count(0)
    expect(item.get_by_role("button", name="却下", exact=True)).to_have_count(0)
    expect(item.get_by_label("承認・却下理由")).to_have_count(0)
    assert requests and set(requests) == {"GET"}
    capture(stale, "review-handoff-inbox", "同じ担当変更後の受付を受信一覧では閲覧だけにする")


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で審査担当の役割が変わった後のタスクを確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で審査担当の役割が変わった後のタスクを確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail(
                "通常幅の明色で審査担当の役割が変わった後のタスクを確認する。"
            ),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail(
                "通常幅の暗色で審査担当の役割が変わった後のタスクを確認する。"
            ),
        ),
    ),
)
def test_review_role_change_reloads_old_detail(
    portal_session: PortalSession, width: int, theme: str, record_property: Callable[[str, object], None]
) -> None:
    """審査担当の役割が変わると、古い画面で判断を送っても審査待ちのまま表示を更新する。"""
    api, page, capture = portal_session
    admin, provider, applicant = (headers(api, role) for role in ("admin", "provider", "consumer"))
    api.put(
        "/api/workspace/units/review",
        headers=admin,
        json={"name": "利用審査部", "kind": "department"},
    ).raise_for_status()
    for subject, leader in (("consumer", False), ("provider", True)):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": "review", "leader": leader},
        ).raise_for_status()
    name = "部署で審査する在庫"
    resource, _ = publish(
        api,
        provider,
        {
            **FORM,
            "name": name,
            "slug": "review-department-stock",
            "offers": {"sandbox": {"route": "custom", "steps": ["unit/review", "provider"]}},
        },
    )
    request = (
        api.post(
            resource + "/requests",
            headers=applicant,
            json={"environment": "sandbox", "project": "finance", "reason": "棚卸しのため"},
        )
        .raise_for_status()
        .json()
    )
    page.set_viewport_size({"width": width, "height": 844})
    open_review_board(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    pending = page.get_by_role("region", name="要対応", exact=True)
    label = re.compile("利用承認依頼.*" + re.escape(name))
    pending.get_by_role("button", name=label).click()
    detail = page.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_text("受付番号 " + request["id"], exact=True)).to_be_visible()
    review_scope = detail.get_by_role("region", name="利用目的と承認範囲")
    expect(review_scope.get_by_text("申請者　consumer", exact=True)).to_be_visible()
    expect(review_scope.get_by_text("利用目的　棚卸しのため", exact=True)).to_be_visible()
    detail.get_by_text("承認経路", exact=True).click()
    route = detail.get_by_role("table", name="承認経路")
    sizing = route.evaluate("""table => {
        const size = element => ({
            client: element.clientWidth, scroll: element.scrollWidth,
            width: Math.round(element.getBoundingClientRect().width),
        });
        const region = table.closest('.result-table');
        const disclosure = table.closest('details');
        const card = table.closest('.task-operation');
        const panel = table.closest('.task-detail');
        return {
            viewport: window.innerWidth, document: size(document.documentElement),
            panel: size(panel), card: size(card), details: size(disclosure),
            region: size(region), table: size(table),
        };
    }""")
    record_property("delegated_review_layout", json.dumps(sizing, sort_keys=True))
    assert sizing["viewport"] == width
    assert (
        sizing["document"]["scroll"] <= width
        and sizing["card"]["width"] <= sizing["panel"]["width"]
        and sizing["region"]["width"] <= sizing["card"]["width"]
    ), "[delegated-review-no-horizontal-overflow] " + str(sizing)
    if width == 390:
        assert sizing["region"]["scroll"] > sizing["region"]["client"], sizing
        details_toggle = detail.get_by_text("承認経路", exact=True)
        details_toggle.focus()
        page.keyboard.press("Tab")
        scroll_region = detail.get_by_role("region", name="承認経路", exact=True)
        expect(scroll_region).to_be_focused()
        handle = scroll_region.element_handle()
        assert handle is not None
        page.keyboard.press("ArrowRight")
        page.wait_for_function("element => element.scrollLeft > 0", arg=handle)
        page.keyboard.press("ArrowLeft")
        page.wait_for_function("element => element.scrollLeft === 0", arg=handle)
    current = route.get_by_role("row").filter(has=page.get_by_role("rowheader", name="1", exact=True))
    expect(current).to_contain_text("reviewのリーダー")
    expect(current).to_contain_text("承認待ち")
    following = route.get_by_role("row").filter(has=page.get_by_role("rowheader", name="2", exact=True))
    expect(following).to_contain_text("提供プロジェクトのメンバー")
    expect(following).to_contain_text("未到達")
    detail.get_by_label("判断理由").fill("担当中に記入した理由")
    capture(page, "review-role-before", "部署リーダーの担当状態で開いた審査")
    original_viewer = api.get("/api/me", headers=provider).raise_for_status().json()
    assert "review" in original_viewer["leads"]
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "provider", "unit_id": "review", "leader": False},
    ).raise_for_status()

    page.once("dialog", lambda dialog: dialog.accept())
    with (
        page.expect_response(
            lambda response: (
                response.request.method == "POST"
                and urlsplit(response.url).path == "/api/requests/" + request["id"]
            )
        ) as decision,
        page.expect_response(
            lambda response: (
                response.request.method == "GET" and urlsplit(response.url).path == "/api/me"
            )
        ) as latest_viewer,
    ):
        detail.get_by_role("button", name="この段階を承認", exact=True).press("Enter")
    assert decision.value.status == 403
    refreshed_viewer = latest_viewer.value.json()
    assert latest_viewer.value.ok and refreshed_viewer["subject"] == original_viewer["subject"]
    assert "review" not in refreshed_viewer["leads"]
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(page, "[review-role-refresh]").to_have_url(re.compile(r"/#/tasks(?:\?.*)?$"))
    expect(
        page.get_by_text(re.compile("最新のタスクを表示しました。")),
        "[review-role-return-notice]",
    ).to_be_visible()
    expect(page.get_by_text("申請状態を更新しました", exact=True)).to_have_count(0)
    expect(detail).to_have_count(0)
    expect(pending.get_by_role("button", name=label)).to_have_count(0)
    expect(
        page.get_by_role("region", name="完了", exact=True).get_by_role("button", name=label)
    ).to_have_count(0)
    rows = api.get("/api/requests", headers=applicant).raise_for_status().json()
    current = next(row for row in rows if row["id"] == request["id"])
    assert (current["status"], current["stage"], current["revision"]) == (
        "pending",
        request["stage"],
        request["revision"],
    )
    capture(page, "review-role-after", "部署リーダー解除後に更新され、旧審査を表示しない一覧")
