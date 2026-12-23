"""承認する前に同じ商品の個人申請とプロジェクト申請を見分ける。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で、目的と承認対象を照合する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で、目的と承認対象を照合する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で、目的と承認対象を照合する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で、目的と承認対象を照合する。"),
        ),
    ),
)
def test_task_review_shows_requested_scope(portal_session: PortalSession, width: int, mode: str) -> None:
    """提供者は目的と許可対象が異なる利用申請を取り違えず、元の列とカードに戻れる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    resource, _ = publish(api, owner, FORM)
    purposes = {"personal": "本人が在庫を確認する", "project": "部署の棚卸しに使う"}
    targets = {"personal": "申請者本人のみ", "project": "申請元プロジェクト全員"}
    issues = {}
    for key, purpose in purposes.items():
        entry = (
            api.post(
                resource + "/requests",
                headers=user,
                json={
                    "project": "finance",
                    "environment": "sandbox",
                    "personal": key == "personal",
                    "reason": purpose,
                },
            )
            .raise_for_status()
            .json()
        )
        assert entry["status"] == "pending" and bool(entry["subject"]) == (key == "personal")
        issues[key] = entry["id"]
    assert issues["personal"] != issues["project"]
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "届いた申請")
    inbox = page.get_by_role("table", name="届いた申請")
    expect(inbox.locator("tbody tr")).to_have_count(2)
    for key, purpose in purposes.items():
        row = inbox.get_by_role("row").filter(has_text=purpose)
        expect(row, "[task-inbox-same-request]").to_contain_text("finance · 検証 · 承認待ち")
        expect(row.locator(f'[id="reason-{issues[key]}"]')).to_have_value("")
        expect(row.get_by_role("button", name="承認", exact=True)).to_be_visible()
        expect(row.get_by_role("button", name="却下", exact=True)).to_be_visible()
    capture(page, "task-scope-inbox", "届いた申請の同じ2件について、環境・状態と判断入口を確認")
    record = inbox.get_by_role("row").filter(has_text=purposes["personal"])
    form = record.locator(f'[id="reason-{issues["personal"]}"]')
    reason = "承認前に対象を確認"
    writes_before = []

    def notice_write(req):
        if req.method == "POST" and "/api/requests/" in req.url:
            writes_before.append(req.url)

    page.on("request", notice_write)
    form.fill(reason)
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as cancelled:
        record.get_by_role("button", name="承認", exact=True).press("Enter")
    assert cancelled.value.type == "confirm"
    assert (
        FORM["name"] in cancelled.value.message
        and "段階を承認しますか" in cancelled.value.message
        and reason in cancelled.value.message
    ), "[inbox-approval-confirmation]"
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(form).to_have_value(reason)
    expect(record.get_by_text("finance · 検証 · 承認待ち", exact=True)).to_be_visible()
    assert not writes_before, "[inbox-approval-cancel-no-write]"
    page.remove_listener("request", notice_write)
    capture(page, "task-scope-inbox-cancelled", "承認確認の取消で判断理由と同じ申請を保持")
    navigate(page, "自分の対応待ち")
    scope = page.get_by_label("審査タスクの表示")
    scope.select_option("project/supply")
    pending = page.locator("#task-filter-要対応")
    pending.press("Enter")
    lane = page.get_by_role("region", name="要対応", exact=True)
    expect(lane.get_by_role("article")).to_have_count(2)
    capture(page, "task-scope-list", "同じAPI・環境に届いた2件の利用申請を選ぶ前の状態")

    writes = []
    page.on(
        "request",
        lambda req: (
            writes.append(req.method)
            if "/api/" in req.url and req.method in {"POST", "PUT", "PATCH", "DELETE"}
            else None
        ),
    )
    detail = page.get_by_role("region", name="タスク詳細", exact=True)
    for key, purpose in purposes.items():
        other = "project" if key == "personal" else "personal"
        ticket = lane.locator(f'[id="ticket-access-{issues[key]}-0"]')
        expect(ticket).to_contain_text("未割当")
        ticket.scroll_into_view_if_needed()
        assert (before := ticket.bounding_box()) is not None
        ticket.press("Enter")
        expect(detail).to_contain_text(issues[key])
        expect(detail).to_contain_text("プロジェクト宛て　supply ／ 未割当")
        review_scope = detail.get_by_role("region", name="利用目的と承認範囲")
        expect(review_scope, "[task-review-scope]").to_be_visible()
        expect(review_scope).to_contain_text("利用目的　" + purpose)
        expect(review_scope).to_contain_text("承認した場合の対象　" + targets[key])
        expect(review_scope).not_to_contain_text(targets[other])
        expect(review_scope).not_to_contain_text(purposes[other])
        expect(detail.get_by_label("判断理由")).to_have_value("")
        expect(detail.get_by_role("button", name="この段階を承認", exact=True)).to_be_visible()
        expect(detail.get_by_role("button", name="却下", exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        capture(page, "task-scope-" + key, "判断前に目的・対象・担当を表示した利用審査")
        page.get_by_role("link", name="タスクボードへ戻る").press("Enter")
        expect(scope).to_have_value("project/supply")
        expect(pending).to_have_attribute("aria-pressed", "true")
        expect(ticket).to_be_focused()
        expect(ticket).to_contain_text("未割当")
        assert (after := ticket.bounding_box()) is not None
        assert abs(after["y"] - before["y"]) <= 1
    assert writes == []

    # 一方だけを選び、ドラッグで同じ確認を経て現在の段階を確定する。
    lane.locator(f'[id="ticket-access-{issues["personal"]}-0"]').press("Enter")
    expect(detail).to_contain_text(issues["personal"])
    reason = "本人の利用目的を確認した"
    detail.get_by_label("判断理由").fill(reason)
    drag = detail.get_by_role("article")
    drop = detail.locator(".task-drop")
    capture(detail, "task-scope-drag-before", "個人申請だけを選んで判断理由を入力した状態")
    page.once("dialog", lambda dialog: dialog.accept())
    with (
        page.expect_event("dialog") as confirmation,
        page.expect_response(
            lambda response: (
                response.request.method == "POST"
                and response.url.endswith("/api/requests/" + issues["personal"])
            )
        ) as accepted,
    ):
        drag.drag_to(drop, source_position={"x": 7, "y": 7})
    assert reason in confirmation.value.message
    assert accepted.value.ok and accepted.value.json()["status"] == "approved"
    if width >= 1100:
        expect(detail.get_by_role("region", name="最終承認の結果")).to_contain_text(reason)
        expect(lane.locator(f'[id="ticket-access-{issues["project"]}-0"]')).to_be_visible()
        page.get_by_role("link", name="タスクボードへ戻る").press("Enter")
    expect(detail).to_have_count(0)
    expect(lane.locator(f'[id="ticket-access-{issues["project"]}-0"]')).to_be_visible()
    rows = api.get("/api/requests", headers=user).raise_for_status().json()
    assert {row["id"]: row["status"] for row in rows} == {
        issues["personal"]: "approved",
        issues["project"]: "pending",
    }
    assert writes == ["POST"], "[task-review-drag-single-step]"
    capture(page, "task-scope-drag-after", "個人申請だけが確定し、プロジェクト申請が残る状態")
