"""同じ商品・環境の申請でも、取下げの確定前に対象を区別する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode", "personal"),
    [
        pytest.param(
            390,
            "dark",
            True,
            id="mobile-personal",
            marks=pytest.mark.case_detail("390pxの暗色で、個人申請だけを取り下げる。"),
        ),
        pytest.param(
            1440,
            "light",
            False,
            id="desktop-project",
            marks=pytest.mark.case_detail("広幅の明色で、プロジェクト申請だけを取り下げる。"),
        ),
        pytest.param(
            1440,
            "dark",
            False,
            id="desktop-project-dark",
            marks=pytest.mark.case_detail("広幅の暗色で、プロジェクト申請だけを取り下げる。"),
        ),
        pytest.param(
            390,
            "light",
            False,
            id="mobile-project-light",
            marks=pytest.mark.case_detail("390pxの明色で、プロジェクト申請だけを取り下げる。"),
        ),
        pytest.param(
            390,
            "dark",
            False,
            id="mobile-project-dark",
            marks=pytest.mark.case_detail("390pxの暗色で、プロジェクト申請だけを取り下げる。"),
        ),
    ],
)
def test_withdraw_confirmation_distinguishes_target(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str, personal: bool
) -> None:
    """確定前に環境と対象を読み分け、中止では更新せず、選んだ申請だけを取り下げる。"""
    api, page, _ = portal_session
    provider, consumer = (headers(api, role) for role in ("provider", "consumer"))
    product = "合成の在庫台帳"
    route, _ = publish(api, provider, {**FORM, "name": product})
    purpose = {True: "個人で台帳を読む", False: "部門で棚卸しを確認"}
    targets = {}
    revisions = {}
    for own in purpose:
        reply = (
            api.post(
                route + "/requests",
                headers=consumer,
                json={
                    "project": "finance",
                    "personal": own,
                    "environment": "sandbox",
                    "reason": purpose[own],
                },
            )
            .raise_for_status()
            .json()
        )
        assert reply["status"] == "pending"
        targets[own] = "/api/requests/" + reply["id"]
        revisions[own] = reply["revision"]
    assert targets[True] != targets[False]

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "自分の申請")
    table = page.get_by_role("table", name="自分の申請", exact=True)
    chosen = table.get_by_role("row").filter(has_text=purpose[personal])
    other = table.get_by_role("row").filter(has_text=purpose[not personal])
    form = chosen.get_by_label("取下げ理由")
    untouched = other.get_by_label("取下げ理由")
    draft = "今回は利用しない"
    confirmed = "この申請を取り下げる"
    form.fill(draft)
    untouched.fill("まだ確定していない別の理由")
    action = chosen.get_by_role("button", name="申請を取り下げる", exact=True)
    used: list[tuple[str, dict[str, str]]] = []
    page.on(
        "request",
        lambda req: (
            used.append((urlsplit(req.url).path, req.post_data_json))
            if req.method == "POST" and urlsplit(req.url).path in targets.values()
            else None
        ),
    )
    action.scroll_into_view_if_needed()
    capture_image(
        request.node,
        f"withdraw-target/{request.node.name}",
        page,
        "withdraw-target-before",
        "確定前の申請行",
    )
    action.press("Enter")
    dialog = page.get_by_role("dialog", name="申請を取り下げますか？")
    label = "個人申請" if personal else "プロジェクト申請"
    assert f"{product} · finance · 検証 · {label}" in dialog.inner_text(), (
        "[withdraw-confirm-target] 同じ商品・環境でも確定前に対象を読み分ける"
    )
    expect(dialog).to_contain_text("この申請の審査を終了します")
    expect(dialog.get_by_label("確定時に記録する理由")).to_have_value(draft)
    dialog.get_by_role("button", name="キャンセル", exact=True).click()
    expect(dialog).to_have_count(0)
    expect(action).to_be_focused()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(form).to_have_value(draft)
    expect(untouched).to_have_value("まだ確定していない別の理由")
    expect(chosen.get_by_text("承認待ち", exact=True)).to_be_visible()
    assert not used

    action.press("Enter")
    dialog.get_by_label("確定時に記録する理由").fill(confirmed)
    submit = dialog.get_by_role("button", name="取り下げる", exact=True)
    with page.expect_response(
        lambda response: (
            urlsplit(response.url).path in targets.values() and response.request.method == "POST"
        )
    ) as saved:
        submit.evaluate("(button) => { button.click(); button.click(); }")
    assert saved.value.ok and urlsplit(saved.value.url).path == targets[personal]
    ended = chosen.get_by_text("取下げ済み", exact=True)
    expect(ended).to_be_visible()
    expect(chosen.get_by_text("判断理由　" + confirmed, exact=True)).to_be_visible()
    expect(other.get_by_text("承認待ち", exact=True)).to_be_visible()
    payload = {"action": "withdraw", "revision": revisions[personal], "reason": confirmed}
    assert used == [(targets[personal], payload)]
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    ended.scroll_into_view_if_needed()
    capture_image(
        request.node,
        f"withdraw-target/{request.node.name}",
        page,
        "withdraw-target-after",
        "選んだ申請だけを取り下げた",
    )
