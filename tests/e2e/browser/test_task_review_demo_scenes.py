"""提供者が実際の審査詳細から理由を入力し、一件を承認する場面を照合する。"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_personal_review_board import open_review_board, tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]

VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で申請理由と承認前の操作を確認する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で申請理由と承認前の操作を確認する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で申請理由と承認前の操作を確認する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で申請理由と承認前の操作を確認する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で申請理由と承認前の操作を確認する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で申請理由と承認前の操作を確認する。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_provider_review_reason_and_confirmation(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """同じ申請の目的と対象を読み、理由を入力して提供者の承認を一度だけ確定する。"""
    api, page, _ = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    title, other = "倉庫在庫照会", "棚卸し集計"
    purpose = "棚卸しの際に倉庫の在庫を照合する"
    decision_reason = "棚卸し業務の在庫を照合する用途のため承認します。"

    def pending(name: str, slug: str) -> dict:
        resource, _ = publish(
            api,
            owner,
            {**FORM, "name": name, "slug": slug, "offers": {"sandbox": {"route": "provider"}}},
        )
        applicant = {
            "environment": "sandbox",
            "project": "finance",
            "personal": False,
            "reason": purpose,
        }
        result = api.post(resource + "/requests", headers=user, json=applicant).raise_for_status().json()
        assert result["status"] == "pending"
        return result

    original = pending(title, "stock-review-demo")
    other_pending = pending(other, "catalog-review-neighbor")
    page.set_viewport_size({"width": width, "height": 844})
    open_review_board(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    queue = page.get_by_role("region", name="要対応", exact=True)
    card = queue.get_by_role("button", name=re.compile(f"利用承認依頼.*{re.escape(title)}"))
    other_card = queue.get_by_role("button", name=re.compile(f"利用承認依頼.*{re.escape(other)}"))
    expect(other_card).to_be_visible()
    tab_to(page, card)
    page.keyboard.press("Enter")
    detail = page.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(detail.get_by_text("受付番号 " + original["id"], exact=True)).to_be_visible()
    task_key = urlsplit(page.url).fragment.split("/")[2]
    assert task_key.startswith("REV-")
    expect(detail.get_by_text("申請元　finance · 検証", exact=True)).to_be_visible()
    scope = detail.get_by_role("region", name="利用目的と承認範囲")
    expect(scope.get_by_text("利用目的　" + purpose, exact=True)).to_be_visible()
    expect(scope.get_by_text("承認した場合の対象　申請元プロジェクト全員", exact=True)).to_be_visible()
    decision_path = "/api/requests/" + original["id"]
    sent: list[tuple[str, dict]] = []

    def record(out: Request) -> None:
        path = urlsplit(out.url).path
        if out.method == "POST" and path.startswith("/api/requests/"):
            sent.append((path, out.post_data_json))

    page.on("request", record)
    field = detail.get_by_role("textbox", name="判断理由（必須）", exact=True)
    approval = detail.get_by_role("button", name="この段階を承認", exact=True)
    tab_to(page, field)
    expect(field).to_have_value("")
    capture_scene(request.node, page, 443, 8, "provider", field)
    page.keyboard.insert_text(decision_reason)
    expect(field).to_have_value(decision_reason)
    tab_to(page, approval)
    expect(approval).to_be_enabled()
    assert sent == []
    capture_scene(request.node, page, 443, 13.5, "provider", approval)

    page.once("dialog", lambda dialog: dialog.accept())
    with (
        page.expect_event("dialog") as confirm,
        page.expect_response(
            lambda res: res.request.method == "POST" and urlsplit(res.url).path == decision_path
        ) as submitted,
    ):
        page.keyboard.press("Enter")
    assert title in confirm.value.message and decision_reason in confirm.value.message
    assert submitted.value.ok
    result = submitted.value.json()
    assert (result["id"], result["revision"], result["status"]) == (
        original["id"],
        original["revision"] + 1,
        "approved",
    )
    assert len(sent) == 1 and sent[0][0] == decision_path
    assert sent[0][1]["action"] == "approve" and sent[0][1]["reason"] == decision_reason
    assert sent[0][1]["revision"] == original["revision"]
    expect(card).to_have_count(0)
    expect(other_card).to_be_visible()
    saved = {r["id"]: r for r in api.get("/api/requests", headers=user).raise_for_status().json()}
    assert (saved[other_pending["id"]]["status"], saved[other_pending["id"]]["revision"]) == (
        "pending",
        other_pending["revision"],
    )
    completed = page.get_by_role("region", name="完了", exact=True).get_by_role(
        "button", name=re.compile(f"利用承認依頼.*{re.escape(title)}")
    )
    tab_to(page, completed)
    page.keyboard.press("Enter")
    expect(detail.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(detail.get_by_text("タスクキー " + task_key, exact=True)).to_be_visible()
    assert urlsplit(page.url).fragment == "/tasks/" + task_key
    expect(detail).to_contain_text(decision_reason)
    capture_image(
        request.node,
        f"task-review-demo/{request.node.callspec.id}",
        page,
        "approved-same-receipt",
        "確定後に同じ受付の判断理由を表示し、別申請は要対応のまま",
    )


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_provider_reads_intended_use_before_decision(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """詳細で選んだ申請のIDと目的、利用範囲を確認し、担当外では承認操作を開かない。"""
    api, page, _ = portal_session
    owner, user, manager = (headers(api, role) for role in ("provider", "consumer", "admin"))
    colleague = (
        api.post(
            "/api/members",
            headers=manager,
            json={
                "email": "scene-reviewer@example.test",
                "full_name": "合成 審査担当",
                "project": "supply",
            },
        )
        .raise_for_status()
        .json()["subject"]
    )
    title, purpose = "合成倉庫在庫", "棚卸しの際に合成の倉庫在庫を照合する"
    resource, _ = publish(
        api,
        owner,
        {
            **FORM,
            "name": title,
            "slug": "scene-scope-review",
            "offers": {"sandbox": {"route": "provider"}},
        },
    )
    original = (
        api.post(
            resource + "/requests",
            headers=user,
            json={"environment": "sandbox", "project": "finance", "personal": False, "reason": purpose},
        )
        .raise_for_status()
        .json()
    )
    assert original["status"] == "pending"
    page.set_viewport_size({"width": width, "height": 900})
    open_review_board(api, page, "提供チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    card_name = re.compile(f"利用承認依頼.*{re.escape(title)}")
    queue = page.get_by_role("region", name="要対応", exact=True)
    card = queue.get_by_role("button", name=card_name)
    card.press("Enter")
    detail = page.get_by_role("region", name="タスク詳細")
    scope = detail.get_by_role("region", name="利用目的と承認範囲")
    expect(detail.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(detail.get_by_text("受付番号 " + original["id"], exact=True)).to_be_visible()
    expect(detail.get_by_text("申請元　finance · 検証", exact=True)).to_be_visible()
    expect(scope.get_by_text("利用目的　" + purpose, exact=True)).to_be_visible()
    expect(scope.get_by_text("承認した場合の対象　申請元プロジェクト全員", exact=True)).to_be_visible()
    expect(detail.get_by_role("textbox", name="判断理由（必須）", exact=True)).to_have_value("")
    expect(detail.get_by_role("button", name="この段階を承認", exact=True)).to_be_visible()
    capture_scene(request.node, page, 443, 3.5, "provider", scope)
    capture_image(
        request.node,
        f"chapter09/{width}-{theme}",
        page,
        "selected-request-purpose",
        "同じ申請の受付番号、目的と利用対象を判断前に確認",
    )

    writes: list[str] = []

    def observe(out: Request) -> None:
        if out.method == "POST" and urlsplit(out.url).path.startswith("/api/requests/"):
            writes.append(out.url)

    page.on("request", observe)
    detail.get_by_role("button", name="担当者を変更", exact=True).click()
    detail.get_by_label("担当者", exact=True).select_option(colleague)
    detail.get_by_role("button", name="担当を保存", exact=True).click()
    assigned = page.get_by_role("region", name="担当中").get_by_role("button", name=card_name)
    expect(assigned).to_have_count(1)
    page.get_by_label("審査タスクの表示").select_option("project/supply")
    assigned.press("Enter")
    expect(detail.get_by_text("受付番号 " + original["id"], exact=True)).to_be_visible()
    expect(detail).to_contain_text("合成 審査担当")
    expect(detail.get_by_role("button", name="この段階を承認", exact=True)).to_have_count(0)
    expect(detail.get_by_role("textbox", name="判断理由（必須）", exact=True)).to_have_count(0)
    assert writes == []
    rows = api.get("/api/requests", headers=user).raise_for_status().json()
    assert next(row for row in rows if row["id"] == original["id"])["status"] == "pending"
