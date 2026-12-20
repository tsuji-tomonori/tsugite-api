"""組織の編集取消と、既存の所属情報を参照して追加する画面を確認する。"""

import re
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Page, Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def prepare_directory(api: httpx.Client, admin: dict[str, str]) -> tuple[str, str]:
    """一覧の別ページと、他人と役割が異なる二人分の既存所属を作る。"""
    units = [
        ("directory-head", "department", "組織表示本部", ""),
        ("directory-depth", "department", "企画室", "directory-head"),
        ("directory-oncall", "department", "技術窓口", ""),
        ("finance", "project", "経理連携", "directory-depth"),
    ]
    for kind in ("department", "project"):
        units.extend((f"directory-{kind}-{i:02}", kind, f"一覧確認{i:02}", "") for i in range(12))
    for key, kind, name, parent in units:
        api.put(
            f"/api/workspace/units/{key}",
            headers=admin,
            json={"kind": kind, "name": name, "parent": parent},
        ).raise_for_status()

    people = []
    for key, name in (("chosen", "所属確認 花子"), ("other", "別所属 太郎")):
        created = api.post(
            "/api/members",
            headers=admin,
            json={"email": f"{key}-directory@example.test", "full_name": name, "project": "finance"},
        ).raise_for_status()
        people.append(created.json()["subject"])
    selected, other = people
    for who, key, title, lead in (
        (selected, "directory-depth", "企画担当", True),
        (selected, "directory-oncall", "技術兼務", False),
        (selected, "finance", "月次担当", False),
        (other, "directory-oncall", "別人専用役職", True),
    ):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": who, "unit_id": key, "leader": lead, "title": title},
        ).raise_for_status()
    return selected, other


def cancel_edit(page: Page, root: str, label: str) -> tuple[str, str]:
    """別ページの編集取消では、ページと行フォーカスが初めの位置に戻る。"""
    navigate(page, label)
    table = page.get_by_role("table", name=label + "一覧")
    page.get_by_role("link", name="次へ", exact=True).click()
    expect(page).to_have_url(re.compile(rf"#/{root}/page/2$"))
    rows = table.locator("tbody th a")
    expect(rows.first).to_be_visible()
    values = rows.all_text_contents()
    assert len(values) > 1
    row = rows.nth(1)
    selected = row.get_attribute("href")
    assert selected and selected.startswith(f"#/{root}/detail/")
    row.click()
    page.get_by_role("link", name=label + "を編集", exact=True).click()
    edit = selected.replace("/detail/", "/edit/", 1)
    expect(page).to_have_url(re.compile(re.escape(edit) + "$"))
    page.get_by_label("名称", exact=True).fill("取消する変更")
    page.get_by_role("link", name="キャンセル", exact=True).click()
    expect(page, "[directory-edit-return-page]").to_have_url(re.compile(rf"#/{root}/page/2$"))
    expect(rows).to_have_text(values)
    expect(row, "[directory-edit-return-row]").to_be_focused()
    return selected, edit


def check_membership_preview(page: Page, selected: str, other: str) -> None:
    """候補を切り替えたとき本人の表示だけが変わり、入力はそのまま残る。"""
    preview = page.get_by_role("complementary", name="所属追加の参考")
    tree = preview.get_by_text("組織表示本部 / 企画室", exact=True)
    expect(tree, "[directory-visible-hierarchy]").to_be_visible()
    expect(preview).to_contain_text("外部で管理される所属などは表示されない場合があります。")
    current = preview.locator("#org-current-affiliations").get_by_role("listitem")
    expect(current).to_have_text(["ユーザーを選ぶと、確認できる所属を表示します。"])
    chooser = page.get_by_label("ユーザー", exact=True)
    title = page.get_by_label("役職", exact=True)
    title.fill("追加時の役職メモ")
    chooser.select_option(selected)
    expect(current, "[directory-own-affiliations]").to_have_text(
        [
            "プロジェクト：組織表示本部 / 企画室 / 経理連携（メンバー・月次担当）",
            "部署：技術窓口（メンバー・技術兼務）",
            "部署：組織表示本部 / 企画室（リーダー・企画担当）",
        ]
    )
    chooser.select_option(other)
    expect(current).to_have_text(
        [
            "プロジェクト：組織表示本部 / 企画室 / 経理連携（メンバー）",
            "部署：技術窓口（リーダー・別人専用役職）",
        ]
    )
    expect(title).to_have_value("追加時の役職メモ")
    chooser.select_option(selected)
    expect(preview).not_to_contain_text("別人専用役職")
    expect(title).to_have_value("追加時の役職メモ")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390px明色の組織編集と所属追加。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("390px暗色の組織編集と所属追加。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440px明色の組織編集と所属追加。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("1440px暗色の組織編集と所属追加。"),
        ),
    ),
)
def test_workspace_directory_context(portal_session: PortalSession, width: int, theme: str) -> None:
    """編集取消は一覧のページと行に戻り、所属追加で対象者の見える兼務と部署階層だけを出す。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    people = prepare_directory(api, admin)
    before = api.get("/api/workspace", headers=admin).raise_for_status().json()
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    writes = []

    def observe(request: Request) -> None:
        path = urlsplit(request.url).path
        if path.startswith("/api/") and request.method in ("POST", "PUT", "DELETE", "PATCH"):
            writes.append((request.method, path))

    page.on("request", observe)
    for root, label in (("departments", "部署"), ("projects", "プロジェクト")):
        selected, edit = cancel_edit(page, root, label)
        capture(page, root + "-edit-return", "編集取消で元のページと対象行に戻る")
        page.goto(str(api.base_url).rstrip("/") + "/" + edit)
        page.reload()
        page.get_by_label("名称", exact=True).fill("保存しない直接編集")
        page.get_by_role("link", name="キャンセル", exact=True).click()
        expect(page).to_have_url(re.compile(re.escape(selected) + "$"))
        expect(page.get_by_role("link", name=label + "を編集", exact=True)).to_be_visible()

    for root, label, target in (
        ("departments", "部署", "組織表示本部"),
        ("projects", "プロジェクト", "一覧確認00"),
    ):
        navigate(page, label)
        if root == "departments":
            page.get_by_role("link", name="次へ", exact=True).click()
        page.get_by_role("link", name=target, exact=True).click()
        page.get_by_role("link", name="メンバーを追加", exact=True).click()
        check_membership_preview(page, *people)
        capture(page, root + "-membership-preview", "追加前に対象者の現在所属と部署階層を確認する")
    assert not writes
    after = api.get("/api/workspace", headers=admin).raise_for_status().json()
    assert (after["units"], after["memberships"]) == (before["units"], before["memberships"])
