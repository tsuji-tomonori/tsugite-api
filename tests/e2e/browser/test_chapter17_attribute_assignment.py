"""同じ任意属性値へ、選んだ利用者だけをメンバーとして割り当てる。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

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
        marks=pytest.mark.case_detail(f"幅{width}pxの{theme}で同じ属性値と所属者を照合する。"),
    )
    for identifier, width, theme in DEFAULT_CAPTURE_CASES
)


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_admin_assigns_exact_attribute_member(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """本人の項目・値と一般メンバーの設定だけを保存し、同名の対照には適用しない。"""
    api, page, _ = portal_session
    admin = headers(api, "admin")
    target, neighbor = "area-target@example.test", "area-neighbor@example.test"
    name, label, field_key = "合成 倉庫担当", "担当領域", "ch17-area"
    value, value_key = "倉庫運用", "ch17-warehouse"
    subject, other = [
        api.post(
            "/api/members",
            headers=admin,
            json={"email": account, "full_name": name, "project": "finance"},
        )
        .raise_for_status()
        .json()["subject"]
        for account in (target, neighbor)
    ]
    target_token, other_token = (headers(api, account) for account in (target, neighbor))
    route = "/api/workspace"
    membership = route + "/memberships"
    value_endpoint = route + "/units/" + value_key
    api.put(
        route + "/metadata/" + field_key,
        headers=admin,
        json={"label": label, "public_values": False},
    ).raise_for_status()

    def workspace(account: dict[str, str]) -> dict:
        return api.get(route, headers=account).raise_for_status().json()

    def persona(account: dict[str, str]) -> dict:
        return api.get("/api/me", headers=account).raise_for_status().json()

    initial_people = [persona(account) for account in (target_token, other_token)]
    assert [person["subject"] for person in initial_people] == [subject, other]
    assert all(person["projects"] == ["finance"] and not person["admin"] for person in initial_people)
    calls: list[tuple[str, str]] = []

    def observe(wire: Request) -> None:
        path = urlsplit(wire.url).path
        if path.startswith(route + "/") and wire.method in {"POST", "PUT", "PATCH", "DELETE"}:
            calls.append((wire.method, path))

    page.on("request", observe)
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "属性一覧")
    fields = page.get_by_role("table", name="メタデータ項目")
    field_link = fields.get_by_role("link", name=label, exact=True)
    expect(field_link).to_have_attribute("href", "#/attributes/" + field_key)
    expect(field_link.locator("xpath=ancestor::tr")).to_contain_text("任意項目")
    expect(fields.get_by_text("標準項目", exact=True)).to_have_count(2)
    field_link.press("Enter")
    page.get_by_role("link", name="値を追加", exact=True).press("Enter")
    page.get_by_label("名称", exact=True).fill(value)
    page.get_by_label("識別子", exact=True).fill(value_key)
    with page.expect_response(
        lambda reply: reply.request.method == "PUT" and urlsplit(reply.url).path == value_endpoint
    ) as created:
        page.get_by_role("button", name="保存", exact=True).press("Enter")
    assert created.value.ok and created.value.request.post_data_json["kind"] == field_key
    assert any(
        (row["id"], row["name"], row["kind"]) == (value_key, value, field_key)
        for row in workspace(admin)["units"]
    )
    page.get_by_role("link", name="メンバーを追加", exact=True).press("Enter")
    expect(page.get_by_role("heading", name=value, exact=True)).to_be_visible()
    expect(page.get_by_text(value_key, exact=True)).to_be_visible()
    choices = page.get_by_label("ユーザー", exact=True)
    expect(choices.get_by_role("option", name=f"{target}（{name}）", exact=True)).to_have_attribute(
        "value", subject
    )
    expect(choices.get_by_role("option", name=f"{neighbor}（{name}）", exact=True)).to_have_attribute(
        "value", other
    )
    choices.select_option(subject)
    role = page.get_by_label("メンバーの閲覧権限", exact=True)
    role.select_option("no")
    expect(role.locator("option:checked")).to_have_text("メンバー")
    expect(choices).to_have_value(subject)
    assert calls == [("PUT", value_endpoint)]
    assert not any(row["unit_id"] == value_key for row in workspace(admin)["memberships"])
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    panel = choices.locator("xpath=ancestor::section[1]")
    capture_scene(request.node, page, 451, 14, "admin", panel)
    capture_image(
        request.node,
        request.node.name,
        page,
        "chapter17-selected-attribute-member",
        "担当領域の倉庫運用に、選択した利用者をメンバーとして設定",
    )

    with page.expect_response(
        lambda reply: reply.request.method == "PUT" and urlsplit(reply.url).path == membership
    ) as assigned:
        page.get_by_role("button", name="所属を保存", exact=True).press("Enter")
    expected = {"subject": subject, "unit_id": value_key, "title": "", "leader": False}
    assert assigned.value.ok and assigned.value.request.post_data_json == expected
    roster = page.get_by_role("table", name="直接の所属メンバー")
    expect(roster).to_contain_text(target)
    page.reload()
    expect(roster).to_be_visible(timeout=30_000)
    expect(roster).to_contain_text(target)
    expect(roster).not_to_contain_text(neighbor)
    assigned_members = [row for row in workspace(admin)["memberships"] if row["unit_id"] == value_key]
    assert [{key: row[key] for key in expected} for row in assigned_members] == [expected]
    for account, person in zip((target_token, other_token), initial_people, strict=True):
        assert persona(account)["projects"] == person["projects"]
        assert persona(account)["admin"] == person["admin"]
    assert any(row["id"] == value_key for row in workspace(target_token)["units"])
    assert not any(row["id"] == value_key for row in workspace(other_token)["units"])
    assert calls == [("PUT", value_endpoint), ("PUT", membership)]
