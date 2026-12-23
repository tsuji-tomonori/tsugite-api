"""管理者が選んだ一人の退任確定後だけ、更新済みの名簿と結果を確認する。"""

from datetime import UTC, datetime
from urllib.parse import quote, urlsplit

import pytest
from playwright.sync_api import Request, expect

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
        marks=pytest.mark.case_detail(f"幅{width}pxの{theme}で対象の削除結果と他の名簿行を照合する。"),
    )
    for identifier, width, theme in DEFAULT_CAPTURE_CASES
)


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_admin_sees_only_confirmed_member_retirement(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """一人の削除が確定した名簿に戻り、対象を示す結果と変わらない他の行を確認する。"""
    api, page, _ = portal_session
    admin = headers(api, "admin")
    target, neighbor = "retirement-target@example.test", "retirement-neighbor@example.test"
    full_name = "合成 退任担当"
    selected = [
        api.post(
            "/api/members",
            headers=admin,
            json={"email": address, "full_name": full_name, "project": "finance"},
        )
        .raise_for_status()
        .json()["subject"]
        for address in (target, neighbor)
    ]
    subject, other = selected
    endpoint = "/api/members/" + quote(subject, safe="")
    expected = f"{full_name}（{target}） を削除しました。発行済みの個人トークンも利用できません。"

    def roster() -> dict[str, dict[str, object]]:
        body = api.get("/api/members", headers=admin, params={"limit": 60}).raise_for_status().json()
        assert not body["next"]
        return {row["subject"]: row for row in body["items"]}

    original = roster()
    assert original[subject]["username"] == target and not original[subject]["admin"]
    assert {key for key, row in original.items() if row["admin"]} == {"admin"}
    member = headers(api, neighbor)
    assert api.get("/api/members", headers=member).status_code == 403
    assert api.get("/api/me", headers=member).raise_for_status().json()["subject"] == other
    assert (
        api.put("/api/members/admin/admin-role", headers=admin, json={"admin": False}).status_code == 409
    )
    assert api.delete("/api/members/admin", headers=admin).status_code == 409
    assert roster() == original
    assert original[other]["username"] == neighbor and original[other]["project"] == "finance"
    requests: list[tuple[str, str]] = []

    def observe(out: Request) -> None:
        if out.method in {"POST", "PUT", "PATCH", "DELETE"}:
            path = urlsplit(out.url).path
            if path.startswith("/api/members"):
                requests.append((out.method, path))

    page.on("request", observe)
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "管理者")
    # 名簿に時刻は表示しない。撮影側の時計だけを固定し、削除や監査サーバーの時刻には触れない。
    page.clock.set_fixed_time(datetime(2026, 12, 1, 6, 42, tzinfo=UTC))
    assert page.evaluate("new Date().toISOString()") == "2026-12-01T06:42:00.000Z"
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "ユーザー管理")
    table = page.get_by_role("table", name="登録ユーザー", exact=True)
    row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=target, exact=True))
    neighbor_row = table.get_by_role("row").filter(
        has=page.get_by_role("rowheader", name=neighbor, exact=True)
    )
    expect(neighbor_row).to_contain_text(full_name)
    roster_url = page.url
    detail = row.get_by_role("link", name="権限・アカウントの詳細", exact=True)
    expect(detail).to_have_attribute("href", "#/members/manage/" + quote(subject, safe=""))
    expect(neighbor_row.get_by_role("link", name="権限・アカウントの詳細")).to_have_attribute(
        "href", "#/members/manage/" + quote(other, safe="")
    )
    expect(table.get_by_role("button", name="削除", exact=True)).to_have_count(0)
    expect(row.get_by_role("rowheader", name=target, exact=True)).to_be_visible()
    expect(row.get_by_role("cell", name="なし", exact=True)).to_be_visible()
    # 一覧では削除を送らない。現行の安全な詳細入口だけを選ぶ。
    tab_to(page, detail)
    expect(detail).to_be_focused()
    assert requests == [] and roster() == original
    selection_mark = detail
    if width == 390:
        # 横に長い名簿では、別人と区別できるユーザー名側を残す。
        page.get_by_role("region", name="登録ユーザー", exact=True).evaluate("(el) => el.scrollLeft = 0")
        identity = row.get_by_role("rowheader", name=target, exact=True)
        selection_mark = row.get_by_role("cell", name=full_name, exact=True).locator("span")
        for control in (identity, selection_mark):
            assert control.evaluate(
                "(el) => {const r=el.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth;}"
            )
    capture_scene(request.node, page, 451, 23, "admin", selection_mark)
    capture_image(
        request.node,
        request.node.name,
        page,
        "member-retirement-selected-row",
        "削除を送らず対象に一致する利用者の詳細を選ぶ",
    )
    detail.press("Enter")
    expect(page.get_by_role("heading", name=target, exact=True)).to_be_visible()
    removal = page.get_by_role("button", name="削除", exact=True)

    tab_to(page, removal)
    removal.press("Enter")
    dialog = page.get_by_role("dialog", name="利用者の削除を確認")
    expect(dialog.get_by_text("対象：" + target, exact=True)).to_be_visible()
    expect(dialog.get_by_text("氏名：" + full_name, exact=True)).to_be_visible()
    expect(dialog.get_by_text("連絡先：" + original[subject]["email"], exact=True)).to_be_visible()
    expect(
        dialog.get_by_text("所属プロジェクト：" + original[subject]["project"], exact=True)
    ).to_be_visible()
    expect(dialog).not_to_contain_text(neighbor)
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    expect(dialog.get_by_text("削除した利用者はログインできなくなります。")).to_be_visible()
    expect(dialog.get_by_text("発行済みの個人トークンも使えなくなります。")).to_be_visible()
    capture_scene(request.node, page, 451, 27, "admin", dialog)
    cancel = dialog.get_by_role("button", name="キャンセル", exact=True)
    expect(cancel).to_be_focused()
    cancel.press("Enter")
    expect(dialog).not_to_be_visible()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(removal).to_be_focused()
    assert requests == [] and roster() == original
    expect(page.get_by_role("status").filter(has_text=expected)).to_have_count(0)

    removal.press("Enter")
    with page.expect_response(
        lambda reply: reply.request.method == "DELETE" and urlsplit(reply.url).path == endpoint
    ) as accepted:
        dialog.get_by_role("button", name="削除する", exact=True).press("Enter")
    assert accepted.value.status == 200 and accepted.value.json() == {"deleted": True}
    expect(page).to_have_url(roster_url)
    expect(table).to_be_visible()
    expect(row).to_have_count(0)
    expect(neighbor_row).to_contain_text("finance")
    notice = page.get_by_role("status").filter(has_text=expected)
    expect(notice, "[member-retirement-confirmed-notice]").to_be_visible()
    assert roster() == {key: value for key, value in original.items() if key != subject}
    assert requests == [("DELETE", endpoint)]
    assert api.get("/api/me", headers=admin).raise_for_status().json()["admin"] is True
    assert api.get("/api/me", headers=member).raise_for_status().json()["subject"] == other
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    if width == 390:
        assert notice.evaluate(
            "(el) => {const r=el.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth;}"
        )
        scroll = table.locator("xpath=..")
        assert scroll.evaluate("(el) => el.getBoundingClientRect().width <= innerWidth")
    capture_scene(request.node, page, 451, 31, "admin", notice)
    capture_image(
        request.node,
        request.node.name,
        page,
        "member-retirement-result",
        "対象の確定結果と更新済みの名簿",
    )

    page.reload()
    expect(table).to_be_visible()
    expect(row).to_have_count(0)
    expect(neighbor_row).to_be_visible()
    expect(notice).to_have_count(0)
    assert requests == [("DELETE", endpoint)]
