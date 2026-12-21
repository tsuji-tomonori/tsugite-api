"""同じ提供者が3件の判断をキーボードで続け、受付・版・通信を対応付ける。"""

import re
from collections import Counter
from urllib.parse import urlsplit

from playwright.sync_api import Request, Route, expect

from tests.e2e.browser.test_personal_review_board import open_review_board, tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, portal_session, publish
from tests.support.catalog import FORM, headers

__all__ = ["portal_session"]


def test_three_reviews_by_keyboard(portal_session: PortalSession) -> None:
    """同じ提供者が異なる受付3件を続けて判断し、別の完了カードから元のフォーカスに戻る。"""
    api, page, capture = portal_session
    owner, applicant = (headers(api, role) for role in ("provider", "consumer"))
    cases = (
        ("月別在庫", "keyboard-review-month", "棚卸の集計", "集計条件を確認", "approve", "approved"),
        ("支店在庫", "keyboard-review-branch", "店頭の棚卸", "対象の説明が不足", "reject", "rejected"),
        ("拠点在庫", "keyboard-review-base", "倉庫の棚卸", "利用目的を確認", "approve", "approved"),
    )
    seeds = {}
    for name, slug, purpose, *_ in cases:
        url, _ = publish(
            api,
            owner,
            {**FORM, "name": name, "slug": slug, "offers": {"sandbox": {"route": "provider"}}},
        )
        data = {"environment": "sandbox", "project": "finance", "personal": False, "reason": purpose}
        row = api.post(url + "/requests", headers=applicant, json=data).raise_for_status().json()
        assert (row["asset_id"], row["environment"], row["project"], row["status"]) == (
            url.rsplit("/", 1)[1],
            "sandbox",
            "finance",
            "pending",
        )
        seeds[name] = row
    assert len({row["id"] for row in seeds.values()}) == 3

    page.set_viewport_size({"width": 390, "height": 844})
    page.emulate_media(color_scheme="dark")
    open_review_board(api, page, "提供チーム")
    busy = page.locator("#app")
    queue = page.get_by_role("region", name="要対応", exact=True)
    count = page.locator('[id="task-filter-要対応"] .task-count')
    expect(count).to_have_text("3件")
    expect(busy).not_to_have_attribute("aria-busy", "true")
    board_url = page.url
    detail = page.get_by_role("region", name="タスク詳細", exact=True)
    writes = []
    list_reads: Counter[str] = Counter()
    board_endpoints = (
        "/api/requests",
        "/api/publication-requests",
        "/api/inquiry-board",
        "/api/task-reviews",
    )

    def record(outgoing: Request) -> None:
        path = urlsplit(outgoing.url).path
        if not path.startswith("/api/"):
            return
        if outgoing.method != "GET":
            writes.append((outgoing.method, path, outgoing.post_data_json))
        elif path in board_endpoints:
            list_reads[path] += 1

    def read_requests():
        rows = api.get("/api/requests", headers=applicant).raise_for_status().json()
        return {row["id"]: (row["status"], row["revision"]) for row in rows}

    def matches(url: str) -> bool:
        return urlsplit(url).path == path

    page.on("request", record)
    expected_writes = []
    expected_state = {row["id"]: ("pending", row["revision"]) for row in seeds.values()}
    task_keys = {}
    for index, (name, _, purpose, reason, decision, status) in enumerate(cases):
        original = seeds[name]
        key = original["id"]
        path = "/api/requests/" + key
        card = queue.get_by_role("button", name=re.compile("利用承認依頼.*" + re.escape(name)))
        tab_to(page, card)
        page.keyboard.press("Enter")
        expect(detail.get_by_role("heading", name=name, exact=True)).to_be_visible()
        expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible()
        expect(detail.get_by_text("申請元　finance · 検証", exact=True)).to_be_visible()
        scope = detail.get_by_role("region", name="利用目的と承認範囲")
        expect(scope.get_by_text("利用目的　" + purpose, exact=True)).to_be_visible()
        expect(
            scope.get_by_text("承認した場合の対象　申請元プロジェクト全員", exact=True)
        ).to_be_visible()
        location = page.url
        task_keys[name] = urlsplit(location).fragment.split("/")[2]
        assert task_keys[name].startswith("REV-")
        field = detail.get_by_label("判断理由")
        operation = detail.get_by_role(
            "button", name="この段階を承認" if decision == "approve" else "却下", exact=True
        )
        tab_to(page, field)
        expect(field, "[three-reviews-no-reason-carryover]").to_have_value("")
        page.keyboard.insert_text(reason)
        expect(field).to_have_value(reason)
        tab_to(page, operation)
        assert writes == expected_writes
        before_reads = list_reads.copy()
        if index == 0:
            page.once("dialog", lambda dialog: dialog.dismiss())
            with page.expect_event("dialog") as cancelled:
                page.keyboard.press("Enter")
            assert cancelled.value.type == "confirm" and name in cancelled.value.message
            assert "現在の段階" in cancelled.value.message and reason in cancelled.value.message
            expect(busy).not_to_have_attribute("aria-busy", "true")
            expect(page).to_have_url(location)
            expect(field).to_have_value(reason)
            expect(operation).to_be_focused()
            assert writes == [] and list_reads == before_reads and read_requests() == expected_state

        page.once("dialog", lambda dialog: dialog.accept(reason if decision == "reject" else None))
        if index == 0:
            held: list[Route] = []

            def hold(route: Route) -> None:
                held.append(route)

            page.route(matches, hold)
            with (
                page.expect_event("dialog") as confirmation,
                page.expect_request(lambda out: out.method == "POST" and matches(out.url)),
            ):
                page.keyboard.press("Enter")
            expect(operation).to_be_disabled()
            expect(busy).to_have_attribute("aria-busy", "true")
            page.keyboard.press("Enter")
            page.keyboard.press("Enter")
            assert len(held) == len(writes) == 1 and list_reads == before_reads
            with page.expect_response(
                lambda reply: reply.request.method == "POST" and matches(reply.url)
            ) as response:
                held.pop().continue_()
            page.unroute(matches, hold)
        else:
            with (
                page.expect_event("dialog") as confirmation,
                page.expect_response(
                    lambda reply: reply.request.method == "POST" and matches(reply.url)
                ) as response,
            ):
                page.keyboard.press("Enter")

        assert name in confirmation.value.message
        assert confirmation.value.type == ("prompt" if decision == "reject" else "confirm")
        if decision == "reject":
            assert confirmation.value.default_value == reason
        else:
            assert "現在の段階" in confirmation.value.message and reason in confirmation.value.message
        assert response.value.ok
        result = response.value.json()
        assert (result["id"], result["revision"], result["status"]) == (
            key,
            original["revision"] + 1,
            status,
        )
        expected_state[key] = (status, original["revision"] + 1)
        expect(page).to_have_url(board_url)
        expect(detail).to_have_count(0)
        expect(count).to_have_text(f"{2 - index}件")
        expect(busy).not_to_have_attribute("aria-busy", "true")
        assert list_reads - before_reads == Counter(dict.fromkeys(board_endpoints, 1))
        expected_writes.append(
            ("POST", path, {"action": decision, "revision": original["revision"], "reason": reason})
        )
        assert writes == expected_writes and read_requests() == expected_state

    assert len(set(task_keys.values())) == 3
    completed = page.get_by_role("region", name="完了", exact=True)
    expect(completed.get_by_role("button")).to_have_count(3)
    capture(
        completed, "three-keyboard-reviews", "3件が別の受付として完了し、同じ判断を重ねて送っていない"
    )
    previous_name, _, _, previous_reason, *_ = cases[1]
    old_card = completed.get_by_role("button", name=re.compile(previous_name + ".*却下"))
    reads_after_writes = list_reads.copy()
    tab_to(page, old_card)
    page.keyboard.press("Enter")
    expect(detail.get_by_role("heading", name=previous_name, exact=True)).to_be_visible()
    expect(detail.get_by_text("タスクキー " + task_keys[previous_name], exact=True)).to_be_visible()
    expect(detail).to_contain_text(previous_reason)
    expect(detail).not_to_contain_text(cases[2][3])
    tab_to(page, page.get_by_role("link", name="タスクボードへ戻る"))
    page.keyboard.press("Enter")
    expect(detail).to_have_count(0)
    expect(page).to_have_url(board_url)
    expect(old_card, "[three-reviews-focus-correct-card]").to_be_focused()
    assert list_reads == reads_after_writes and writes == expected_writes
    reviews = api.get("/api/task-reviews", headers=owner).raise_for_status().json()
    assert sorted(
        (row["name"], row["action"], row["detail"], row["environment"], row["final"]) for row in reviews
    ) == sorted((name, decision, reason, "sandbox", True) for name, _, _, reason, decision, _ in cases)
    capture(
        old_card,
        "three-keyboard-reviews-return",
        "別の完了カードに入り直しても、元のカードにフォーカスを戻す",
    )
