"""管理者が一覧の対象と人数を取り違えず、一般の一覧には集計を渡さない。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Page, Response, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene

__all__ = ["portal_session"]

VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("390pxの明色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("390pxの暗色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("1280pxの明色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("1280pxの暗色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("1440pxの明色で選択した組織の表示と操作を確認する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("1440pxの暗色で選択した組織の表示と操作を確認する。"),
    ),
)


def is_summary(response: Response) -> bool:
    return urlsplit(response.url).path == "/api/workspace/unit-summaries"


def add_child_affiliation(page: Page, request: pytest.FixtureRequest) -> None:
    """すでに上位に所属する同じ利用者を、子部署に追加する。"""
    navigate(page, "部署")
    page.get_by_role("link", name="集計試験部署01", exact=True).click()
    page.get_by_role("link", name="メンバーを追加", exact=True).click()
    page_root = page.locator("#app")
    person = page.get_by_label("ユーザー", exact=True)
    expect(person).to_be_visible()
    expect(page_root).not_to_have_attribute("aria-busy", "true")
    if not person.locator('option[value="provider"]').count():
        load = page.get_by_role("button", name="登録ユーザーを読み込む", exact=True)
        with page.expect_response(
            lambda response: (
                response.request.method == "GET" and urlsplit(response.url).path == "/api/members"
            )
        ) as directory:
            load.click()
        assert directory.value.ok
        assert any(item["subject"] == "provider" for item in directory.value.json()["items"])
        # 描画後だけ消える最初の読み込みボタンを待ち、旧フォームを編集しない。
        expect(load).to_have_count(0)
        expect(page_root).not_to_have_attribute("aria-busy", "true")
    expect(person.locator('option[value="provider"]')).to_have_count(1)
    person.select_option("provider")
    expect(person).to_have_value("provider")
    reference = page.get_by_role("complementary", name="所属追加の参考")
    expect(reference.get_by_text("集計試験部署00 / 集計試験部署01", exact=True)).to_be_visible()
    expect(reference.locator("#org-current-affiliations")).to_contain_text("部署：集計試験部署00")
    expect(reference.locator("#org-current-affiliations")).not_to_contain_text(
        "部署：集計試験部署00 / 集計試験部署01"
    )
    title = page.get_by_label("役職", exact=True)
    title.fill("担当者")
    expect(title).to_have_value("担当者")
    page.get_by_label("管理権限", exact=True).select_option("no")
    save = page.get_by_role("button", name="所属を保存", exact=True)
    save.scroll_into_view_if_needed()
    expect(save).to_be_in_viewport()
    expect(page_root).not_to_have_attribute("aria-busy", "true")
    expect(title).to_have_value("担当者")
    capture_scene(request.node, page, 452, 4, "admin", save)
    with page.expect_response(
        lambda response: (
            response.request.method == "PUT"
            and urlsplit(response.url).path == "/api/workspace/memberships"
        )
    ) as saved:
        save.click()
    assert saved.value.ok
    assert saved.value.request.post_data_json["unit_id"] == "summary-department-01"
    assert saved.value.request.post_data_json["subject"] == "provider"
    assert saved.value.request.post_data_json["title"] == "担当者"
    assert saved.value.request.post_data_json["leader"] is False
    expect(page.get_by_role("status").filter(has_text="所属と役職を保存しました")).to_be_visible()
    roster = page.get_by_role("table", name="直接の所属メンバー")
    expect(roster.get_by_role("row").filter(has_text="provider")).to_contain_text("担当者")
    capture_image(
        request.node,
        request.node.name,
        page,
        "workspace-child-affiliation-saved",
        "元の所属を保ち、追加先に同じ人の役職を保存した結果",
    )


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_workspace_summary_pages(
    portal_session: PortalSession, width: int, theme: str, request: pytest.FixtureRequest
) -> None:
    """対象は表示中の一ページだけで、子・別組織の所属や旧ページの応答を集計しない。"""
    api, page, capture = portal_session
    admin, member = (headers(api, name) for name in ("admin", "consumer"))
    profile = api.get("/api/me/profile", headers=member).raise_for_status().json()
    api.patch(
        "/api/me/profile",
        headers=member,
        json={
            "revision": profile["revision"],
            "full_name": "組織試験の名前",
            "display_name": "合成リーダー",
        },
    ).raise_for_status()
    for kind, label in (("department", "部署"), ("project", "プロジェクト")):
        for n in range(12):
            api.put(
                f"/api/workspace/units/summary-{kind}-{n:02d}",
                headers=admin,
                json={
                    "kind": kind,
                    "name": f"集計試験{label}{n:02d}",
                    "parent": "summary-department-00" if kind == "department" and n == 1 else "",
                    **({"interest_access": "off"} if kind == "project" else {}),
                },
            ).raise_for_status()
        for subject in ("consumer", "provider"):
            api.put(
                "/api/workspace/memberships",
                headers=admin,
                json={
                    "subject": subject,
                    "unit_id": f"summary-{kind}-00",
                    "leader": subject == "consumer",
                },
            ).raise_for_status()
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": "provider", "unit_id": f"summary-{kind}-11"},
        ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "consumer", "unit_id": "summary-department-01", "leader": True},
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 950})
    with page.expect_response(
        lambda response: response.ok and urlsplit(response.url).path == "/api/me"
    ) as identity:
        open_portal(api, page, "管理者")
    assert identity.value.json()["admin"] is True
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    for kind, label in (("department", "部署"), ("project", "プロジェクト")):
        table = page.get_by_role("table", name=f"{label}一覧")
        with page.expect_response(is_summary) as first:
            navigate(page, label)
        assert first.value.ok
        keys = parse_qs(urlsplit(first.value.url).query)["keys"]
        assert len(keys) == len(set(keys)) == 10 and f"summary-{kind}-11" not in keys
        target = table.get_by_role("row").filter(
            has=page.get_by_role("link", name=f"集計試験{label}00", exact=True)
        )
        expect(target.get_by_role("cell", name="2人", exact=True)).to_be_visible()
        expect(target.get_by_role("cell", name="合成リーダー", exact=True)).to_be_visible()
        focus = table.get_by_role(
            "link",
            name="集計試験部署01" if kind == "department" else "集計試験プロジェクト00",
            exact=True,
        )
        if kind == "department":
            child = table.get_by_role("row").filter(
                has=page.get_by_role("link", name="集計試験部署01", exact=True)
            )
            expect(child.get_by_role("cell", name="1人", exact=True)).to_be_visible()
            expect(child.get_by_role("cell", name="合成リーダー", exact=True)).to_be_visible()
            expect(child).to_contain_text("集計試験部署00")
        expect(focus).to_be_visible()
        capture_scene(request.node, page, 452, 0 if kind == "department" else 8, "admin", focus)
        with page.expect_response(is_summary) as second:
            page.get_by_role("link", name="次へ", exact=True).click()
        assert second.value.ok
        second_keys = parse_qs(urlsplit(second.value.url).query)["keys"]
        assert 1 <= len(second_keys) <= 10 and not set(second_keys) & set(keys)
        last = table.get_by_role("row").filter(
            has=page.get_by_role("link", name=f"集計試験{label}11", exact=True)
        )
        expect(last.get_by_role("cell", name="1人", exact=True)).to_be_visible()
        expect(last.get_by_role("cell", name="なし", exact=True)).to_be_visible()
        expect(table.get_by_text("合成リーダー")).to_have_count(0)
        capture(page, f"workspace-summary-{kind}", "表示ページだけの実際の所属とリーダー")
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        if kind == "department":
            base_rows = api.get("/api/workspace", headers=admin).raise_for_status().json()["memberships"]
            base_parent = next(
                row
                for row in base_rows
                if (row["subject"], row["unit_id"]) == ("provider", "summary-department-00")
            )
            add_child_affiliation(page, request)
            rows = api.get("/api/workspace", headers=admin).raise_for_status().json()["memberships"]
            assert base_parent in rows
            additions = [
                (row["title"], row["leader"])
                for row in rows
                if (row["subject"], row["unit_id"]) == ("provider", "summary-department-01")
            ]
            assert additions == [("担当者", False)]

    browser = page.context.browser
    assert browser
    viewer = browser.new_page(viewport={"width": width, "height": 950})
    try:
        reads: list[str] = []
        viewer.on(
            "request",
            lambda req: (
                reads.append(req.url)
                if urlsplit(req.url).path == "/api/workspace/unit-summaries"
                else None
            ),
        )
        open_portal(api, viewer, "利用チーム")
        navigate(viewer, "プロジェクト")
        table = viewer.get_by_role("table", name="プロジェクト一覧")
        expect(table.get_by_role("columnheader", name="人数", exact=True)).to_have_count(0)
        expect(table.get_by_role("columnheader", name="リーダー", exact=True)).to_have_count(0)
        assert reads == []
    finally:
        viewer.close()
