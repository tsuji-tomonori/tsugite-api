"""担当リーダーが同じ受付の第1段階だけを画面から判断する。"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Dialog, Request, expect

from tests.e2e.browser.test_personal_review_board import tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, portal_session, publish
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]

VIEWS = (
    pytest.param(390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色")),
    pytest.param(390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色")),
    pytest.param(1280, "light", id="standard-light", marks=pytest.mark.case_detail("1280pxの明色")),
    pytest.param(1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("1280pxの暗色")),
    pytest.param(1440, "light", id="wide-light", marks=pytest.mark.case_detail("1440pxの明色")),
    pytest.param(1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色")),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_leader_reviews_first_delegated_stage(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """承認開始前は送信せず、提供者の最終承認までは同じ利用資格での呼び出しを拒否する。"""
    api, page, _ = portal_session
    admin, provider, applicant = (headers(api, role) for role in ("admin", "provider", "consumer"))
    unit, email = "scene-review", "leader-review-scene@example.test"
    title, purpose = "合成入出庫予定", "日次の入出庫予定を照合するため"
    api.put(
        "/api/workspace/units/" + unit,
        headers=admin,
        json={"name": "合成審査部", "kind": "department"},
    ).raise_for_status()
    member = (
        api.post(
            "/api/members",
            headers=admin,
            json={"full_name": "合成担当者", "email": email, "role": "consumer", "project": "finance"},
        )
        .raise_for_status()
        .json()
    )
    for subject, lead in (("consumer", False), (member["subject"], True)):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": unit, "leader": lead},
        ).raise_for_status()
    leader = headers(api, email)
    me = api.get("/api/me", headers=leader).raise_for_status().json()
    assert not me["admin"] and me["subject"] == member["subject"] and unit in me["leads"]
    saved_steps = ["unit/" + unit, "provider"]
    resource, asset = publish(
        api,
        provider,
        {
            **FORM,
            "name": title,
            "slug": "leader-review-demo",
            "offers": {"sandbox": {"route": "custom", "steps": saved_steps}},
        },
    )
    row = (
        api.post(
            resource + "/requests",
            headers=applicant,
            json={"environment": "sandbox", "project": "finance", "personal": False, "reason": purpose},
        )
        .raise_for_status()
        .json()
    )
    assert row["status"] == "pending" and row["stage"] == saved_steps[0]
    assert row["application"]["steps"] == saved_steps
    target = "/api/requests/" + row["id"]
    call = invocation_headers(api, applicant)
    invoke = f"/api/invoke/{asset['id']}/sandbox/finance/items"
    assert api.get(invoke, headers=call).status_code == 403

    page.set_viewport_size({"width": width, "height": 940})
    page.goto(str(api.base_url))
    page.get_by_text("追加したユーザーでログイン").click()
    page.get_by_label("登録メールアドレス").fill(email)
    page.get_by_role("button", name="このユーザーでログイン").click()
    expect(page.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "自分の対応待ち")
    page.get_by_label("審査タスクの表示").select_option("all")
    queue = page.get_by_role("region", name="要対応", exact=True)
    card = queue.get_by_role("button", name=re.compile("利用承認依頼.*" + re.escape(title)))
    sent: list[tuple[str, dict]] = []

    def record(out: Request) -> None:
        path = urlsplit(out.url).path
        if out.method == "POST" and path.startswith("/api/requests/"):
            sent.append((path, out.post_data_json))

    page.on("request", record)
    tab_to(page, card)
    card.press("Enter")
    detail = page.get_by_role("region", name="タスク詳細")
    article = detail.locator("article.task-access-review")
    expect(article.get_by_role("heading", name=title, exact=True)).to_be_visible()
    assert urlsplit(page.url).fragment.startswith("/tasks/REV-")
    expect(article.get_by_text("受付番号 " + row["id"], exact=True)).to_be_visible()
    expect(article.get_by_text("申請元　finance · 検証", exact=True)).to_be_visible()
    expect(article.get_by_text("申請者　consumer", exact=True)).to_be_visible()
    expect(article.get_by_text("利用目的　" + purpose, exact=True)).to_be_visible()
    expect(article.get_by_text("承認した場合の対象　申請元プロジェクト全員", exact=True)).to_be_visible()
    expect(article.get_by_text(re.compile("^第1段階"))).to_be_visible()
    expect(
        article.get_by_text("次の承認担当　第2段階　提供プロジェクトのメンバー", exact=True)
    ).to_be_visible()
    expect(article.get_by_role("note")).to_have_text("提供者が最終承認すると利用を開始できます。")
    reason = article.get_by_label("判断理由（必須）", exact=True)
    tab_to(page, reason)
    expect(reason).to_be_focused()
    expect(reason).to_have_value("")
    if width == 390:
        assert article.evaluate("(element) => element.getBoundingClientRect().width <= innerWidth")
    assert not sent
    capture_scene(request.node, page, 449, 4, "leader", article)
    capture_image(
        request.node,
        f"leader-review/{width}-{theme}",
        page,
        "delegated-review-before-confirmation",
        "第1段階の同じ受付、空の判断理由、申請時に保存した次の提供者承認",
    )

    reason.fill("対象の部署で目的を確認")
    approve = article.get_by_role("button", name="この段階を承認", exact=True)
    tab_to(page, approve)
    assert not sent
    messages: list[str] = []

    def accept(confirmation: Dialog) -> None:
        messages.append(confirmation.message)
        confirmation.accept()

    page.once("dialog", accept)
    with page.expect_response(
        lambda res: res.request.method == "POST" and urlsplit(res.url).path == target
    ) as submitted:
        approve.press("Enter")
    assert submitted.value.ok and len(messages) == 1
    assert title in messages[0] and "対象の部署で目的を確認" in messages[0]
    current = submitted.value.json()
    assert (current["id"], current["stage"], current["status"]) == (row["id"], "provider", "pending")
    payload = {"action": "approve", "revision": row["revision"], "reason": "対象の部署で目的を確認"}
    assert sent == [(target, payload)]
    records = current["application"]["decisions"]
    assert len(records) == 1 and records[0]["actor"] == member["subject"]
    assert current["application"]["steps"] == saved_steps
    assert api.get(invoke, headers=call).status_code == 403

    own = api.get("/api/task-reviews", headers=leader).raise_for_status().json()
    snapshot = next(item for item in own if item["name"] == title)
    for key, expected in (
        ("review_applicant", "consumer"),
        ("review_purpose", purpose),
        ("review_scope", "project"),
        ("review_next_stage", "provider"),
    ):
        assert snapshot[key] == expected
    history_path = "/api/tasks/REV-" + snapshot["id"]
    assert api.get(history_path, headers=provider).status_code == 404
    assert api.get(history_path, headers=applicant).status_code == 404
    navigate(page, "自分の対応待ち")
    history = page.get_by_role("region", name="途中段階の判断履歴")
    history.get_by_role("button", name=re.compile("利用承認依頼.*" + re.escape(title))).press("Enter")
    recorded = page.get_by_role("region", name="タスク詳細").locator("article.task-operation")
    for value in (
        "申請者：consumer",
        "利用目的：" + purpose,
        "申請範囲：プロジェクト全員",
        "判断直後の次の承認担当：provider",
        "対象の部署で目的を確認",
    ):
        expect(recorded.get_by_text(value, exact=True)).to_be_visible()
    capture_scene(request.node, page, 449, 9, "leader", recorded)
    capture_image(
        request.node,
        f"leader-review/{width}-{theme}",
        page,
        "intermediate-review-receipt",
        "自分が行った途中判断と次担当",
    )

    final = (
        api.post(
            target,
            headers=provider,
            json={"action": "approve", "revision": current["revision"], "reason": "提供者が最終確認"},
        )
        .raise_for_status()
        .json()
    )
    assert (final["id"], final["status"]) == (row["id"], "approved")
    assert api.get(invoke, headers=call).status_code == 200
