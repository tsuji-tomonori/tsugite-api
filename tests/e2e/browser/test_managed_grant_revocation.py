"""利用権の管理で取消対象を区別し、確認の中止と確定の結果を照合する。"""

from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, publish
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate


def prepare_leader(api: httpx.Client, workspace: str) -> str:
    """既存の追加ユーザーと名簿の手順で、別々の担当範囲を用意する。"""
    admin = headers(api, "admin")
    for unit, kind, parent, name in (
        ("grant-division", "department", "", "棚卸部"),
        ("finance", "project", "grant-division", "finance"),
        ("grant-neighbor", "project", "", "別担当プロジェクト"),
    ):
        api.put(
            "/api/workspace/units/" + unit,
            headers=admin,
            json={"name": name, "kind": kind, "parent": parent},
        ).raise_for_status()
    email = "grant-lead@example.org"
    account = (
        api.post(
            "/api/members",
            headers=admin,
            json={"full_name": "担当 花子", "email": email, "role": "consumer", "project": "finance"},
        )
        .raise_for_status()
        .json()
    )
    for subject, unit, leader in (
        (account["subject"], workspace, True),
        ("consumer", "grant-neighbor", False),
    ):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": unit, "leader": leader},
        ).raise_for_status()
    actor = api.get("/api/me", headers=headers(api, email)).raise_for_status().json()
    assert not actor["admin"] and FORM["owner"] not in actor["owners"]
    assert actor["leads"] == [workspace]
    return email


@pytest.mark.parametrize(
    ("width", "mode", "personal", "workspace"),
    (
        pytest.param(
            390,
            "light",
            True,
            "",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で個人の利用権を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            False,
            "",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で共有の利用権を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            False,
            "",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で共有の利用権を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            True,
            "",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で個人の利用権を確認する。"),
        ),
        pytest.param(
            390,
            "light",
            True,
            "grant-division",
            id="department-leader-mobile-light",
            marks=pytest.mark.case_detail("部署リーダーが狭幅の明色で配下の個人の利用権を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            False,
            "grant-division",
            id="department-leader-wide-dark",
            marks=pytest.mark.case_detail("部署リーダーが通常幅の暗色で配下の共有の利用権を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            True,
            "finance",
            id="project-leader-mobile-dark",
            marks=pytest.mark.case_detail("プロジェクトリーダーが狭幅の暗色で個人の利用権を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            False,
            "finance",
            id="project-leader-wide-light",
            marks=pytest.mark.case_detail(
                "プロジェクトリーダーが通常幅の明色で共有の利用権を確認する。"
            ),
        ),
    ),
)
def test_managed_grant_revocation_confirmation(
    portal_session: PortalSession, width: int, mode: str, personal: bool, workspace: str
) -> None:
    """管理一覧の確認を閉じると入力・利用権を保ち、確定すると選んだ一件だけを取り消す。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    title, person = "合成在庫照会", "照合 花子"
    api.patch(
        "/api/me/profile", headers=user, json={"revision": 0, "full_name": person}
    ).raise_for_status()
    resource, _ = publish(api, owner, {**FORM, "name": title})
    leader_email = prepare_leader(api, workspace) if workspace else ""
    applications = [("finance", True, "sandbox"), ("finance", False, "production")]
    if workspace:
        applications.append(("grant-neighbor", personal, "sandbox" if personal else "production"))
    grants: dict[tuple[str, bool], str] = {}
    for project, is_personal, environment in applications:
        applied = (
            api.post(
                resource + "/requests",
                headers=user,
                json={
                    "project": project,
                    "environment": environment,
                    "personal": is_personal,
                    "reason": "棚卸しの照合",
                },
            )
            .raise_for_status()
            .json()
        )
        approved = (
            api.post(
                "/api/requests/" + applied["id"],
                headers=owner,
                json={"action": "approve", "reason": "利用内容を確認", "revision": applied["revision"]},
            )
            .raise_for_status()
            .json()
        )
        assert approved["status"] == "approved" and bool(approved["subject"]) == is_personal
        grants[project, is_personal] = approved["id"]

    def read_rights() -> dict[str, dict[str, Any]]:
        return {
            item["id"]: item
            for item in api.get("/api/requests", headers=user).raise_for_status().json()
            if item["id"] in grants.values()
        }

    before = read_rights()
    assert set(before) == set(grants.values())
    selected, unaffected = grants["finance", personal], grants["finance", not personal]
    environment, other_environment = ("検証", "本番") if personal else ("本番", "検証")
    audience = "個人 · " + person if personal else "プロジェクト全体"
    page.set_viewport_size({"width": width, "height": 844})
    if leader_email:
        page.goto(str(api.base_url))
        page.get_by_text("追加したユーザーでログイン", exact=True).click()
        page.get_by_label("登録メールアドレス").fill(leader_email)
        page.get_by_role("button", name="このユーザーでログイン").click()
        expect(page.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
    else:
        open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード", exact=True).select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "利用権限の管理")
    table = page.get_by_role("table", name="利用権限の管理")
    if workspace:
        expect(table.locator("tbody tr"), "[leader-grant-scope]").to_have_count(2)
        expect(table.get_by_text("別担当プロジェクト", exact=True)).to_have_count(0)
    row = table.get_by_role("row").filter(has=page.get_by_role("cell", name=environment, exact=True))
    other = table.get_by_role("row").filter(
        has=page.get_by_role("cell", name=other_environment, exact=True)
    )
    expect(row.get_by_role("rowheader", name=title, exact=True)).to_be_visible()
    expect(row.get_by_role("cell", name=audience, exact=True)).to_be_visible()
    choice = row.get_by_role("button", name=title, exact=True)
    choice.press("Enter")
    expect(choice).to_have_attribute("aria-pressed", "true")
    panel = page.get_by_role("region", name=title, exact=True)
    expect(panel.get_by_text(environment, exact=True)).to_be_visible()
    expect(panel.get_by_text(audience, exact=True)).to_be_visible()
    reason = panel.get_by_label("取消理由", exact=False)
    button = panel.get_by_role("button", name="権限を取り消す", exact=True)
    active_reason = "利用目的を終えたため"
    reason.fill(active_reason)
    other.get_by_role("button", name=title, exact=True).click()
    expect(panel.get_by_text(other_environment, exact=True)).to_be_visible()
    expect(reason, "[grant-independent-reason]").to_have_value("")
    choice.click()
    expect(reason).to_have_value(active_reason)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture(page, "grant-confirm-before", "取り消す利用権の環境と対象、入力した理由を表示")
    writes: list[tuple[str, str, Any]] = []

    def track(item: Request) -> None:
        path = urlsplit(item.url).path
        if item.method in {"POST", "PUT", "PATCH", "DELETE"} and path.startswith("/api/"):
            writes.append((item.method, path, item.post_data_json))

    page.on("request", track)
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as cancelled:
        button.press("Enter")
    message = cancelled.value.message
    scope = "個人：" + person if personal else "プロジェクト全体"
    assert cancelled.value.type == "prompt"
    assert f"{title} · finance · {environment} · {scope}" in message, "[grant-confirm-target]"
    assert "利用権を取り消しますか" in message and "APIキーを失効" not in message
    assert cancelled.value.default_value == active_reason
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(reason).to_have_value(active_reason)
    expect(other).to_be_visible()
    assert not writes and read_rights() == before, "[grant-cancel-no-write]"
    capture(page, "grant-confirm-cancelled", "取消確認の中止後も両方の利用権と入力中の理由を維持")

    endpoint = "/api/requests/" + selected
    page.once("dialog", lambda dialog: dialog.accept(dialog.default_value))
    with page.expect_response(
        lambda response: response.request.method == "POST" and urlsplit(response.url).path == endpoint
    ) as revoked:
        button.click()
    assert revoked.value.ok and revoked.value.json()["status"] == "revoked"
    expect(row).to_have_count(0)
    expect(other).to_be_visible()
    assert writes == [
        (
            "POST",
            endpoint,
            {"action": "revoke", "revision": before[selected]["revision"], "reason": active_reason},
        )
    ]
    after = read_rights()
    assert after[selected]["status"] == "revoked" and after[selected]["decision_reason"] == active_reason
    assert after[unaffected] == before[unaffected], "[grant-other-unchanged]"
    if workspace:
        unrelated = grants["grant-neighbor", personal]
        assert after[unrelated] == before[unrelated], "[leader-neighbor-unchanged]"
        expect(table.locator("tbody tr"), "[leader-grant-scope-after]").to_have_count(1)
        expect(table.get_by_text("別担当プロジェクト", exact=True)).to_have_count(0)
    capture(
        page, "grant-confirm-managed-after", "確定した利用権だけが管理一覧から消え、別環境の利用権が残る"
    )

    browser = page.context.browser
    assert browser is not None
    applicant = browser.new_page(viewport={"width": width, "height": 844})
    try:
        open_portal(api, applicant, "利用チーム")
        applicant.get_by_label("表示モード", exact=True).select_option(mode)
        expect(applicant.locator("html")).to_have_attribute("data-mode", mode)
        navigate(applicant, "自分の申請")
        own_list = applicant.get_by_role("table", name="自分の申請", exact=True)
        affected_row = own_list.get_by_role("row").filter(has_text=f"finance · {environment}")
        unaffected_row = own_list.get_by_role("row").filter(has_text=f"finance · {other_environment}")
        expect(affected_row.get_by_text("取消済み", exact=True)).to_be_visible()
        expect(affected_row.get_by_text("判断理由　" + active_reason, exact=True)).to_be_visible()
        expect(unaffected_row.get_by_text("利用中", exact=True)).to_be_visible()
        if workspace:
            unrelated_row = own_list.get_by_role("row").filter(
                has_text=f"grant-neighbor · {environment}"
            )
            expect(unrelated_row.get_by_text("利用中", exact=True)).to_be_visible()
        capture(
            applicant,
            "grant-confirm-applicant-after",
            "申請者に取消済みと理由、別の利用権の利用中を表示",
        )
    finally:
        applicant.close()
