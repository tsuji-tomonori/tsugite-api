"""既存のメールアドレスに招待を送った場合の訂正手順を確認する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で招待の重複を訂正できる。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で招待の重複を訂正できる。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で招待の重複を訂正できる。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅の暗色で招待の重複を訂正できる。"),
        ),
    ],
)
def test_duplicate_invitation_keeps_input_until_corrected(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """同じメールの招待では入力を保ち、メールだけの訂正で別の利用者を一度だけ追加できる。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    prefix = "invitation-collision-"
    existing, corrected = (f"{prefix}{item}@example.test" for item in ("existing", "new"))
    original = {
        "email": existing,
        "full_name": "試験 既存",
        "display_name": "既存",
        "project": "finance",
    }
    identity = (
        api.post("/api/members", headers=admin, json=original).raise_for_status().json()["subject"]
    )

    def registered() -> dict[str, dict]:
        result = api.get("/api/members", headers=admin, params={"prefix": prefix}).raise_for_status()
        rows = result.json()["items"]
        assert not result.json()["next"]
        assert len(rows) == len({row["email"] for row in rows})
        return {row["email"]: row for row in rows}

    before = registered()
    assert set(before) == {existing} and before[existing]["subject"] == identity
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "ユーザー管理")
    page.get_by_role("link", name="ユーザーを追加", exact=True).click()

    email = page.locator("#member-email")
    full_name = page.locator("#member-full-name")
    display_name = page.locator("#member-display-name")
    project = page.locator("#member-project")
    submit = page.get_by_role("button", name="追加する", exact=True)
    entry = {
        "email": existing,
        "full_name": "試験 新規",
        "display_name": "訂正後も保持",
        "project": "finance",
    }
    email.fill(entry["email"])
    full_name.fill(entry["full_name"])
    display_name.fill(entry["display_name"])
    project.select_option(entry["project"])

    def is_invitation(request: Request) -> bool:
        return request.method == "POST" and urlsplit(request.url).path == "/api/members"

    attempts: list[dict] = []

    def observe(request: Request) -> None:
        if is_invitation(request):
            attempts.append(request.post_data_json)

    page.on("request", observe)
    with page.expect_response(lambda response: is_invitation(response.request)) as denied:
        submit.press("Enter")
    assert denied.value.status == 409
    alert = page.get_by_role("alert").filter(has_text="登録済みです")
    expect(alert).to_be_visible()
    expect(page.get_by_text("ユーザーを追加しました", exact=True)).to_have_count(0)
    expect(submit).to_be_enabled()
    assert (
        email.input_value(),
        full_name.input_value(),
        display_name.input_value(),
        project.input_value(),
    ) == tuple(entry.values()), "[invite-duplicate-keeps-input]"
    assert attempts == [entry] and registered() == before
    capture(alert, "duplicate-invitation-error", "既存メールの案内が出て入力を保持している")

    email.fill(corrected)
    expected = {**entry, "email": corrected}
    with page.expect_response(lambda response: is_invitation(response.request)) as added:
        submit.press("Enter")
    assert added.value.status == 201
    expect(page.get_by_text("ユーザーを追加しました", exact=True)).to_be_visible()
    search = page.get_by_label("ユーザー名の前方一致")
    search.fill(prefix)
    page.get_by_role("button", name="検索", exact=True).click()
    table = page.get_by_role("table", name="登録ユーザー")
    row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=corrected, exact=True))
    expect(row).to_have_count(1)
    expect(row).to_contain_text(entry["full_name"])
    after = registered()
    assert attempts == [entry, expected], "[invite-correction-exactly-once]"
    assert after[existing] == before[existing]
    assert set(after) == {existing, corrected}
    assert (
        after[corrected]["full_name"],
        after[corrected]["display_name"],
        after[corrected]["project"],
    ) == (entry["full_name"], entry["display_name"], entry["project"])
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(row).to_be_visible()
    capture(page, "corrected-invitation-added", "メールの訂正後に一件だけ一覧に追加された")
