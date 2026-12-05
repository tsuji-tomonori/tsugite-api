"""本人が却下理由を参照しながら行う再申請の操作数を検証する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    "width",
    [
        pytest.param(1440, id="desktop", marks=pytest.mark.case_detail("PCで再申請する")),
        pytest.param(390, id="mobile", marks=pytest.mark.case_detail("スマートフォンで再申請する")),
    ],
)
def test_reapply_shortcut(portal_session: PortalSession, width: int) -> None:
    """本人が却下行から3操作で本番の個人申請を再提出し、重複申請は拒否される。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    url, _ = publish(api, owner, FORM)
    form = {"project": "finance", "personal": True, "environment": "production", "reason": "初回の目的"}
    row = api.post(url + "/requests", headers=user, json=form).raise_for_status().json()
    api.post(
        "/api/requests/" + row["id"],
        headers=owner,
        json={"action": "reject", "reason": "棚卸対象を明記", "revision": row["revision"]},
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 850})
    open_portal(api, page, "利用チーム")
    page.get_by_label("画面・API・マニュアルを検索").fill("自分の申請")
    page.locator("#global-suggestions").get_by_role("link", name="画面 自分の申請", exact=True).click()
    page.get_by_role("link", name="内容を修正して再申請").click()
    expect(page.get_by_text("前回の却下理由　棚卸対象を明記")).to_be_visible()
    expect(page.locator("#environment")).to_have_value("production")
    expect(page.locator("#grant-kind")).to_have_value("personal")
    expect(page.locator("#project")).to_have_value("finance")
    expect(page.locator("#reason")).to_have_value("初回の目的")
    capture(page, "reapply-review", "前回の却下理由と申請対象を確認")
    page.locator("#reason").fill("棚卸対象は倉庫在庫")
    page.get_by_role("button", name="申請する", exact=True).click()
    listing = page.get_by_role("table", name="自分の申請")
    expect(listing).to_contain_text("棚卸対象は倉庫在庫")
    expect(listing).to_contain_text("承認待ち")
    assert api.post(url + "/requests", headers=user, json=form).status_code == 409
