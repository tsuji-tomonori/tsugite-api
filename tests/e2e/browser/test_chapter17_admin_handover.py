"""管理者権限の付与前後を、同一のアカウントと所属で照合する。"""

from urllib.parse import parse_qs, quote, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_personal_review_board import tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

VIEWS = tuple(
    pytest.param(
        width,
        theme,
        id=identifier,
        marks=pytest.mark.case_detail(f"幅{width}pxの{theme}で管理者権限の変更前後を照合する。"),
    )
    for identifier, width, theme in DEFAULT_CAPTURE_CASES
)


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_handover_keeps_selected_account_project(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """元の管理者と同名利用者を変更せず、選択したアカウントの所属を維持する。"""
    api, page, _ = portal_session
    admin = headers(api, "admin")
    target, neighbor = "handover-target@example.test", "handover-neighbor@example.test"
    full_name = "合成 権限担当"
    subject, other = [
        api.post(
            "/api/members",
            headers=admin,
            json={"email": email, "full_name": full_name, "project": "finance"},
        )
        .raise_for_status()
        .json()["subject"]
        for email in (target, neighbor)
    ]

    def roster():
        data = api.get("/api/members", headers=admin, params={"limit": 60}).raise_for_status().json()
        assert not data["next"]
        return {row["subject"]: row for row in data["items"]}

    def selected_read(response):
        url = urlsplit(response.url)
        return (
            response.request.method == "GET"
            and url.path == "/api/members"
            and parse_qs(url.query).get("subject_id") == [subject]
        )

    before = roster()
    assert before[subject]["project"] == "finance" and not before[subject]["admin"]
    assert not before[other]["admin"] and before["admin"]["admin"]
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "ユーザー管理")
    row = page.get_by_role("row").filter(has=page.get_by_role("rowheader", name=target, exact=True))
    detail = row.get_by_role("link", name="権限・アカウントの詳細", exact=True)
    tab_to(page, detail)
    with page.expect_response(selected_read) as first:
        detail.press("Enter")
    assert first.value.ok and first.value.json()["items"] == [before[subject]]
    summary = page.get_by_role("region", name="アカウントと現在の権限")
    expect(summary.get_by_text("アカウント：" + target, exact=True)).to_be_visible()
    expect(summary.get_by_text("氏名：" + full_name, exact=True)).to_be_visible()
    expect(summary).not_to_contain_text(neighbor)
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    expect(summary.get_by_text("管理者権限　なし", exact=True)).to_be_visible()
    expect(summary.get_by_text("所属プロジェクト：finance", exact=True)).to_be_visible()
    grant = page.get_by_role("button", name="管理者権限を付与", exact=True)
    tab_to(page, grant)
    capture_scene(request.node, page, 451, 7, "admin", summary)
    capture_image(
        request.node,
        request.node.name,
        page,
        "handover-selected-account-before",
        "対象の同一アカウントと所属を付与前に確認",
    )

    page.once("dialog", lambda dialog: dialog.accept())
    endpoint = "/api/members/" + quote(subject, safe="") + "/admin-role"
    with (
        page.expect_response(
            lambda reply: reply.request.method == "PUT" and urlsplit(reply.url).path == endpoint
        ) as updated,
        page.expect_response(selected_read) as refreshed,
    ):
        grant.press("Enter")
    assert updated.value.ok and updated.value.request.post_data_json == {"admin": True}
    assert refreshed.value.ok
    expected = {**before[subject], "admin": True}
    assert refreshed.value.json()["items"] == [expected]
    expect(summary.get_by_text("アカウント：" + target, exact=True)).to_be_visible()
    expect(summary.get_by_text("氏名：" + full_name, exact=True)).to_be_visible()
    expect(summary).not_to_contain_text(neighbor)
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    expect(summary.get_by_text("管理者権限　あり", exact=True)).to_be_visible()
    expect(summary.get_by_text("所属プロジェクト：finance", exact=True)).to_be_visible()
    expect(page.get_by_role("status").filter(has_text="管理者権限を付与しました")).to_be_visible()
    assert roster() == {**before, subject: expected}
    capture_scene(request.node, page, 451, 11, "admin", summary)
    capture_image(
        request.node,
        request.node.name,
        page,
        "handover-selected-account-after",
        "同じアカウントと所属を付与後に確認",
    )
