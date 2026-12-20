"""招待のメール形式を訂正して同じ利用者を名簿から確認する。"""

from typing import Any
from urllib.parse import quote, unquote, urlsplit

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
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("狭幅・明色で訂正する。")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅・暗色で訂正する。")
        ),
        pytest.param(
            1440, "light", id="wide-light", marks=pytest.mark.case_detail("通常幅・明色で訂正する。")
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅・暗色で訂正する。")
        ),
    ],
)
def test_invalid_invitation_email_can_be_corrected(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """メールの形式不備で名簿を変えず、入力を保って訂正した一件のプロフィールを確認する。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    prefix = "invite-format-"
    existing, invalid, correct = (
        prefix + suffix for suffix in ("existing@example.test", "new", "new@example.test")
    )
    decoy = (
        api.post(
            "/api/members",
            headers=admin,
            json={"email": existing, "full_name": "別の利用者", "project": "finance"},
        )
        .raise_for_status()
        .json()
    )

    def registered() -> dict[str, dict[str, Any]]:
        body = (
            api.get("/api/members", params={"prefix": prefix}, headers=admin).raise_for_status().json()
        )
        rows = body["items"]
        assert not body["next"] and len(rows) == len({row["email"] for row in rows})
        return {row["email"]: row for row in rows}

    before = registered()
    assert set(before) == {existing} and before[existing]["subject"] == decoy["subject"]
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "ユーザー管理")
    page.get_by_role("link", name="ユーザーを追加", exact=True).click()
    expect(page.get_by_role("heading", name="ユーザーを追加", exact=True)).to_be_visible()
    payload = {
        "email": invalid,
        "full_name": "試験 招待訂正",
        "display_name": "保った表示名",
        "project": "finance",
    }
    email, full_name, display_name, project = (
        page.locator("#member-" + key) for key in ("email", "full-name", "display-name", "project")
    )
    email.fill(payload["email"])
    full_name.fill(payload["full_name"])
    display_name.fill(payload["display_name"])
    project.select_option(payload["project"])
    submit = page.get_by_role("button", name="追加する", exact=True)
    attempts: list[dict[str, Any]] = []

    def is_invite(req: Request) -> bool:
        return req.method == "POST" and urlsplit(req.url).path == "/api/members"

    def observe(req: Request) -> None:
        if is_invite(req):
            attempts.append(req.post_data_json)

    page.on("request", observe)
    with page.expect_response(lambda response: is_invite(response.request)) as failed:
        submit.press("Enter")
    assert failed.value.status == 422
    errors = failed.value.json()["detail"]
    assert [item["loc"] for item in errors] == [["body", "email"]]
    expect(email).to_be_focused()
    expect(email).to_have_attribute("aria-invalid", "true")
    expect(email).to_have_attribute("aria-describedby", "member-email-error")
    correction = "メールアドレスを name@example.test のような形式で入力してください。"
    note = page.locator("#member-email-error")
    expect(note).to_be_visible()
    assert note.inner_text() == correction, "[invite-format-japanese-correction]"
    expect(page.get_by_role("alert")).to_have_text(correction)
    expect(page.get_by_text("ユーザーを追加しました", exact=True)).to_have_count(0)
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert attempts == [payload], "[invite-format-payload]"
    assert registered() == before
    for field, value in zip((email, full_name, display_name, project), payload.values(), strict=True):
        expect(field, "[invite-format-keeps-fields]").to_have_value(value)
    capture(page, "invite-email-format-rejected", "メール形式の不備が案内され、四つの入力値が保持される")

    email.fill(correct)
    expect(email).not_to_have_attribute("aria-invalid", "true")
    expect(note).to_have_count(0)
    with page.expect_response(lambda response: is_invite(response.request)) as added:
        submit.press("Enter")
    assert added.value.status == 201
    created = added.value.json()
    expect(page.get_by_text("ユーザーを追加しました", exact=True)).to_be_visible()
    assert attempts == [payload, {**payload, "email": correct}]
    assert created["subject"] != decoy["subject"]
    assert (created["email"], created["full_name"], created["display_name"]) == (
        correct,
        payload["full_name"],
        payload["display_name"],
    )
    after = registered()
    assert set(after) == {existing, correct} and after[existing] == before[existing]
    assert (after[correct]["subject"], after[correct]["project"]) == (
        created["subject"],
        payload["project"],
    )

    page.get_by_label("ユーザー名の前方一致").fill(prefix)
    page.get_by_role("button", name="検索", exact=True).click()
    table = page.get_by_role("table", name="登録ユーザー")
    row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=correct, exact=True))
    expect(row).to_have_count(1)
    expect(row).to_contain_text(payload["full_name"])
    expect(row).to_contain_text(payload["display_name"])
    expect(row).to_contain_text(payload["project"])
    capture(page, "invite-email-corrected-roster", "訂正した新しい利用者が名簿に一件だけ表示される")

    profile_path = "/api/members/" + created["subject"] + "/profile"
    with page.expect_response(
        lambda res: res.request.method == "GET" and unquote(urlsplit(res.url).path) == profile_path
    ) as profile:
        row.get_by_role("button", name="プロフィールを編集", exact=True).click()
    assert profile.value.ok and profile.value.json()["email"] == correct
    base = str(api.base_url).rstrip("/")
    expect(page).to_have_url(base + "/#/member-profile/" + quote(created["subject"], safe=""))
    expect(page.get_by_label("氏名（必須）", exact=True)).to_have_value(payload["full_name"])
    expect(page.get_by_label("表示名（任意）", exact=True)).to_have_value(payload["display_name"])
    assert page.get_by_text("メールアドレス　" + correct, exact=True).is_visible(), (
        "[invite-corrected-profile-email]"
    )
    assert attempts == [payload, {**payload, "email": correct}]
    capture(
        page, "invite-email-corrected-profile", "追加した同じ利用者のプロフィールで訂正内容を確認する"
    )
