"""申請者が並列の承認経路で現在の段階番号と担当を照合する。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_applicant_identifies_parallel_review_stages(portal_session: PortalSession) -> None:
    """担当が重なる並列審査も段階番号で区別し、未到達や承認済みを現在地に含めない。"""
    api, page, capture = portal_session
    owner, admin, applicant = (headers(api, role) for role in ("provider", "admin", "consumer"))
    flow = [
        {"reviewer": "admin", "after": []},
        {"reviewer": "admin", "after": [0]},
        {"reviewer": "admin", "after": []},
        {"reviewer": "admin", "after": [1, 2]},
    ]
    url, _ = publish(api, owner, {**FORM, "offers": {"sandbox": {"route": "flow", "flow": flow}}})
    row = (
        api.post(
            url + "/requests",
            headers=applicant,
            json={"environment": "sandbox", "project": "finance", "reason": "棚卸"},
        )
        .raise_for_status()
        .json()
    )
    open_portal(api, page, "利用チーム")
    navigate(page, "自分の申請")
    listing = page.get_by_role("table", name="自分の申請", exact=True)
    status = listing.get_by_role("row").filter(
        has=page.get_by_role("rowheader", name="在庫", exact=True)
    )
    current = status.locator("td").nth(1).locator("p")
    summary = page.get_by_text("承認経路", exact=True)
    stages = page.get_by_role("table", name="承認経路", exact=True).locator("tbody tr")
    for width, mode in ((1440, "light"), (390, "light"), (390, "dark")):
        page.set_viewport_size({"width": width, "height": 900})
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "true" if width > 780 else "false"
        )
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        expect(
            current, "[parallel-current-stage-numbers] 同じ担当でも現在の段階番号を区別する"
        ).to_have_text("承認待ち　第1段階　管理者・第3段階　管理者")
        summary.press("Enter")
        expect(summary).to_be_focused()
        expect(stages).to_have_count(4)
        for i, state in enumerate(("承認待ち", "未到達", "承認待ち", "未到達")):
            expect(stages.nth(i).get_by_role("rowheader")).to_have_text(str(i + 1))
            expect(stages.nth(i).get_by_role("cell").nth(1)).to_have_text(state)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        capture(page, f"parallel-progress-{width}-{mode}", f"{width}px・{mode}で区別できる現在の段階")
        summary.press("Space")
        expect(stages.first).to_be_hidden()

    reviewer = api.get("/api/me", headers=admin).raise_for_status().json()["subject"]
    reasons = ("本人の用途を確認", "利用条件を確認", "接続範囲を確認", "最終承認")
    for node, reason in enumerate(reasons):
        row = (
            api.post(
                "/api/requests/" + row["id"],
                headers=admin,
                json={"action": "approve", "revision": row["revision"], "reason": reason, "node": node},
            )
            .raise_for_status()
            .json()
        )
        if node == 0:
            page.reload()
            expect(current).to_have_text("承認待ち　第2段階　管理者・第3段階　管理者", timeout=30_000)
            summary.press("Enter")
            expect(stages.nth(0).get_by_role("rowheader")).to_have_text("1")
            expect(
                stages.nth(0).get_by_role("cell").last, "[parallel-decision-actor-stage]"
            ).to_have_text(reviewer + "　" + reasons[0])
            expect(stages.nth(3).get_by_role("cell").last).to_have_text("—")
            expect(stages.nth(3)).to_contain_text("未到達")
            summary.press("Space")
    assert row["status"] == "approved"
    page.reload()
    expect(status.get_by_text("利用中", exact=True)).to_be_visible(timeout=30_000)
    expect(current).to_have_count(0)
    summary.press("Enter")
    expect(stages.get_by_text("承認済み", exact=True)).to_have_count(4)
    for index, reason in enumerate(reasons):
        stage = stages.nth(index)
        expect(stage.get_by_role("rowheader")).to_have_text(str(index + 1))
        expect(stage.get_by_role("cell").last, "[parallel-decision-actor-stage]").to_have_text(
            reviewer + "　" + reason
        )
    capture(page, "parallel-progress-completed", "完了後に現在の承認待ちではなく全段階の判断を表示")
