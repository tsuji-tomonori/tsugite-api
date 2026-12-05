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


def test_application_status_by_target(portal_session: PortalSession) -> None:
    """承認待ちの共有申請は詳細と直接URLで再提出できず、環境・対象を切り替えると申請できる。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    url, asset = publish(api, owner, FORM)
    api.post(
        url + "/requests",
        headers=user,
        json={"project": "finance", "environment": "sandbox", "reason": "月末の棚卸し"},
    ).raise_for_status()
    open_portal(api, page, "利用チーム")
    base = str(api.base_url).rstrip("/") + "/#/"
    page.goto(base + "api/" + asset["id"])
    expect(page.get_by_text("finance · 検証 · 承認待ち")).to_be_visible()
    expect(page.get_by_role("link", name="利用申請へ進む", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="検証の利用申請", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="別の環境・申請対象を選ぶ")).to_be_visible()
    page.goto(base + "apply/" + asset["id"] + "?env=sandbox")
    submit = page.get_by_role("button", name="申請する", exact=True)
    expect(page.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(submit).to_be_hidden()
    capture(page, "application-pending", "承認待ちの対象には申請の状態と確認先を表示")
    page.locator("#environment").select_option("production")
    expect(submit).to_be_visible()
    page.locator("#environment").select_option("sandbox")
    expect(submit).to_be_hidden()
    page.locator("#grant-kind").select_option("personal")
    expect(submit).to_be_visible()
    page.locator("#grant-kind").select_option("project")
    expect(submit).to_be_hidden()
    page.locator("#project").select_option(label="個人ワークスペース")
    expect(page.locator("#grant-kind")).to_have_value("personal")
    expect(submit).to_be_visible()
