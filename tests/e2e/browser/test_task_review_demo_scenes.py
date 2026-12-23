"""提供者が実際の審査詳細から理由を入力し、一件を承認する場面を照合する。"""

import re
from urllib.parse import urlsplit
from uuid import uuid4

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

    check_role_change = width == 1440 and theme == "dark"
    manager = headers(api, "admin") if check_role_change else {}
    if check_role_change:
        api.put(
            "/api/workspace/units/completion-review",
            headers=manager,
            json={"name": "完了確認の隔離用部署", "kind": "department"},
        ).raise_for_status()
        for subject, leader in (("provider", True), ("consumer", False)):
            api.put(
                "/api/workspace/memberships",
                headers=manager,
                json={"subject": subject, "unit_id": "completion-review", "leader": leader},
            ).raise_for_status()

    def pending(name: str, slug: str, environment: str, *, delegated: bool = False) -> dict:
        offer = (
            {"route": "custom", "steps": ["unit/completion-review", "provider"]}
            if delegated
            else {"route": "provider"}
        )
        resource, _ = publish(
            api, owner, {**FORM, "name": name, "slug": slug, "offers": {environment: offer}}
        )
        applicant = {
            "environment": environment,
            "project": "finance",
            "personal": False,
            "reason": purpose,
        }
        result = api.post(resource + "/requests", headers=user, json=applicant).raise_for_status().json()
        assert result["status"] == "pending"
        return result

    original = pending(title, "stock-review-demo", "production")
    other_pending = pending(other, "catalog-review-neighbor", "sandbox", delegated=check_role_change)
    hidden_question = "運営だけに見える合成問い合わせ"
    hidden = (
        api.post(
            "/api/inquiries",
            headers=user,
            json={"inquiry_id": str(uuid4()), "question": hidden_question},
        )
        .raise_for_status()
        .json()
    )
    assert api.get("/api/tasks/INQ-" + hidden["inquiry_id"], headers=owner).status_code == 404
    page.set_viewport_size({"width": width, "height": 844})
    open_review_board(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    queue = page.get_by_role("region", name="要対応", exact=True)
    card = queue.get_by_role("button", name=re.compile(f"利用承認依頼.*{re.escape(title)}"))
    other_card = queue.get_by_role("button", name=re.compile(f"利用承認依頼.*{re.escape(other)}"))
    expect(other_card).to_be_visible()
    waiting_count = page.locator('[id="task-filter-要対応"] .task-count')
    expect(waiting_count).to_have_text("2件")
    expect(page.get_by_text(hidden_question, exact=True)).to_have_count(0)
    tab_to(page, card)
    page.keyboard.press("Enter")
    detail = page.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(detail.get_by_text("受付番号 " + original["id"], exact=True)).to_be_visible()
    task_key = urlsplit(page.url).fragment.split("/")[2]
    assert task_key.startswith("REV-")
    location = page.url
    expect(detail.get_by_text("申請元　finance · 本番", exact=True)).to_be_visible()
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
    assert (result["environment"], result["project"], result["subject"]) == (
        "production",
        "finance",
        None,
    )
    completed = page.get_by_role("region", name="完了", exact=True).get_by_role(
        "button", name=re.compile(f"利用承認依頼.*{re.escape(title)}")
    )
    paired = page.get_by_role("region", name="タスクボードの一覧")
    if width == 390:
        expect(page).to_have_url(re.compile(r"/#/tasks(?:\?.*)?$"))
        expect(waiting_count).to_have_text("1件")
        expect(other_card).to_be_visible()
        tab_to(page, completed)
        page.keyboard.press("Enter")
        expect(page).to_have_url(re.compile(f"/#/tasks/{re.escape(task_key)}$"))
        expect(paired).to_have_count(0)
        shot = detail.get_by_role("article")
    else:
        expect(page).to_have_url(location)
        expect(paired).to_be_visible()
        counts = paired.get_by_role("group", name="このページの件数")
        expect(counts.get_by_text("要対応 1件", exact=True)).to_be_visible()
        expect(counts.get_by_text("完了 1件", exact=True)).to_be_visible()
        expect(other_card).to_be_visible()
        expect(completed).to_have_attribute("aria-current", "page")
        shot = detail.get_by_role("region", name="最終承認の結果")
        expect(shot.get_by_text("承認済み・完了", exact=True)).to_be_visible()

    expect(card).to_have_count(0)
    expect(detail.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(detail.get_by_text("タスクキー " + task_key, exact=True)).to_be_visible()
    expect(detail.get_by_text("自分の判断　承認", exact=True)).to_be_visible()
    expect(detail.get_by_text("finance · 本番", exact=True)).to_be_visible()
    expect(detail.get_by_text(decision_reason, exact=True)).to_be_visible()
    expect(detail.get_by_role("button", name="この段階を承認", exact=True)).to_have_count(0)
    expect(page.get_by_text(hidden_question, exact=True)).to_have_count(0)
    history = api.get("/api/tasks/" + task_key, headers=owner).raise_for_status().json()
    assert (history["id"], history["action"], history["final"], history["detail"]) == (
        task_key.removeprefix("REV-"),
        "approve",
        True,
        decision_reason,
    )
    assert api.get("/api/tasks/" + task_key, headers=user).status_code == 404
    saved = {r["id"]: r for r in api.get("/api/requests", headers=user).raise_for_status().json()}
    assert (saved[original["id"]]["status"], saved[original["id"]]["revision"]) == (
        "approved",
        original["revision"] + 1,
    )
    assert (saved[other_pending["id"]]["status"], saved[other_pending["id"]]["revision"]) == (
        "pending",
        other_pending["revision"],
    )
    capture_scene(request.node, page, 443, 17.5, "provider", shot)
    capture_image(
        request.node,
        f"task-review-demo/{request.node.callspec.id}",
        page,
        "approved-same-receipt",
        "確定後に同じ受付の判断理由を表示し、別申請は要対応のまま",
    )
    tab_to(page, page.get_by_role("link", name="タスクボードへ戻る"))
    page.keyboard.press("Enter")
    expect(detail).to_have_count(0)
    expect(other_card).to_be_visible()
    expect(completed).to_be_focused()
    if width == 1280:
        # 共有URLを直接開くと同じ本人判断だけが表示され、一覧は並ばない。
        page.goto(location)
        expect(detail.get_by_text("タスクキー " + task_key, exact=True)).to_be_visible()
        expect(detail.get_by_text(decision_reason, exact=True)).to_be_visible()
        expect(paired).to_have_count(0)
    if check_role_change:
        # 同一の提供者が担当権限だけを失ったとき、古い欄を履歴から再表示しない。
        api.put(
            "/api/workspace/memberships",
            headers=manager,
            json={"subject": "provider", "unit_id": "completion-review", "leader": False},
        ).raise_for_status()
        identity = api.get("/api/me", headers=owner).raise_for_status().json()
        assert identity["subject"] == "provider" and "completion-review" not in identity["leads"]
        page.go_forward()
        expect(page).to_have_url(location)
        expect(detail.get_by_text(decision_reason, exact=True)).to_be_visible()
        expect(paired).to_have_count(0)
        expect(page.get_by_text(other, exact=True)).to_have_count(0)
        page.go_back()
        expect(detail).to_have_count(0)
        expect(other_card).to_have_count(0)
        latest = api.get("/api/requests", headers=user).raise_for_status().json()
        assert (
            next(row["revision"] for row in latest if row["id"] == other_pending["id"])
            == other_pending["revision"]
        )
    assert len(sent) == 1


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
