"""本人と同じプロジェクトの別の申請者で取り下げ操作の表示を分ける。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_only_applicant_sees_withdrawal(portal_session: PortalSession) -> None:
    """本人の個人・プロジェクト申請だけに操作を出し、別の申請者の審査状況は読める。"""
    api, page, capture = portal_session
    provider, consumer, admin = (headers(api, role) for role in ("provider", "consumer", "admin"))
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance", "subject": "auditor", "title": "担当", "leader": False},
    ).raise_for_status()
    coworker = headers(api, "auditor")
    item, _ = publish(api, provider, FORM)
    for actor, personal, environment, reason in (
        (consumer, True, "sandbox", "本人の個人利用"),
        (consumer, False, "production", "本人が担当する帳票"),
        (coworker, False, "sandbox", "別の担当者の検証"),
    ):
        result = api.post(
            item + "/requests",
            headers=actor,
            json={
                "project": "finance",
                "personal": personal,
                "environment": environment,
                "reason": reason,
            },
        ).raise_for_status()
        assert result.json()["status"] == "pending"

    page.set_viewport_size({"width": 390, "height": 850})
    open_portal(api, page, "利用チーム")
    navigate(page, "自分の申請")
    for reason in ("本人の個人利用", "本人が担当する帳票"):
        own_row = page.get_by_role("row").filter(has_text=reason)
        expect(own_row.get_by_text("承認待ち", exact=True)).to_be_visible()
        expect(own_row.get_by_role("button", name="申請を取り下げる", exact=True)).to_have_count(1)
        expect(own_row.get_by_label("取下げ理由")).to_have_count(1)
    page.get_by_text("所属プロジェクトの申請・利用権（1件）", exact=True).click()
    shared = page.get_by_role("row").filter(has_text="別の担当者の検証")
    expect(shared.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(shared).to_contain_text("申請者 auditor")
    assert shared.get_by_role("button", name="申請を取り下げる", exact=True).count() == 0, (
        "[withdraw-own-only] 別の申請者の行には取り下げを出さない"
    )
    expect(shared.get_by_label("取下げ理由")).to_have_count(0)
    capture(page, "withdraw-own-only", "本人と同じプロジェクトの別の申請者の操作を区別")
