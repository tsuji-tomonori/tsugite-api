"""申請取り下げと提供者の審査が重なったときの申請画面を検証する。"""

from urllib.parse import urlsplit

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_withdraw_conflict_reloads_latest_request(portal_session: PortalSession) -> None:
    """古い状態から取り下げても、先に確定した承認と判断理由を実画面に表示する。"""
    api, page, capture = portal_session
    provider, reader = (headers(api, actor) for actor in ("provider", "consumer"))
    resource, _ = publish(api, provider, FORM)
    rows = [
        api.post(
            resource + "/requests",
            headers=reader,
            json={"project": "finance", "environment": env, "reason": reason},
        )
        .raise_for_status()
        .json()
        for env, reason in (("sandbox", "在庫数を照合する"), ("production", "集計報告を作る"))
    ]
    first, second = rows
    path = "/api/requests/" + first["id"]
    page.set_viewport_size({"width": 390, "height": 850})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option("dark")
    navigate(page, "自分の申請")
    listing = page.get_by_role("table", name="自分の申請")
    main_row = listing.get_by_role("row").filter(has_text="利用目的　在庫数を照合する")
    other_row = listing.get_by_role("row").filter(has_text="利用目的　集計報告を作る")
    expect(main_row.get_by_text("承認待ち", exact=True)).to_be_visible()
    main_row.get_by_label("取下げ理由").fill("原因調査を終了した")
    capture(page, "withdraw-before-conflict", "取り下げ前は検証環境の申請が承認待ち")

    approved = (
        api.post(
            path,
            headers=provider,
            json={"action": "approve", "reason": "申請内容を確認した", "revision": first["revision"]},
        )
        .raise_for_status()
        .json()
    )
    assert approved["status"] == "approved" and approved["revision"] > first["revision"]
    requests: list[str] = []

    def watch(request):
        """古い版の送信一回と、自分の申請を新たに取得したかを記録する。"""
        endpoint = urlsplit(request.url).path
        if endpoint in (path, "/api/requests"):
            requests.append(request.method + " " + endpoint)

    page.on("request", watch)
    page.once("dialog", lambda dialog: dialog.accept(dialog.default_value))
    with page.expect_response(
        lambda res: urlsplit(res.url).path == path and res.request.method == "POST"
    ) as event:
        main_row.get_by_role("button", name="申請を取り下げる", exact=True).press("Enter")
    assert event.value.status == 409
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert main_row.get_by_text("利用中", exact=True).count() == 1, (
        "[withdraw-race-latest] 先に確定した状態を表示する"
    )
    expect(main_row.get_by_text("判断理由　申請内容を確認した", exact=True)).to_be_visible()
    assert main_row.get_by_role("button", name="申請を取り下げる", exact=True).count() == 0
    expect(other_row.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(
        page.get_by_text("別の操作が先に確定したため、申請状況を更新しました。", exact=True)
    ).to_be_visible()
    assert requests == ["POST " + path, "GET /api/requests"]
    saved = {
        row["id"]: row for row in api.get("/api/requests", headers=reader).raise_for_status().json()
    }
    assert saved[first["id"]]["status"] == "approved"
    assert saved[second["id"]]["status"] == "pending"
    capture(page, "withdraw-after-conflict", "競合後に最新の承認と判断理由を表示")
