"""同じ停止の理由を対象の担当画面と専用監査で照合し、通常出力と分ける。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


def confirm_stop(page: Page, panel: Locator, label: str, reason: str, target: str) -> str:
    """入力の保持、単独の停止リクエスト、画面で選び直した同じ理由を確かめる。"""
    field = panel.get_by_label("停止理由")
    button = panel.get_by_role("button", name=label, exact=True)
    field.fill(reason)
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog"):
        button.click()
    expect(field).to_have_value(reason)
    expect(button).to_be_enabled()
    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_response(
        lambda response: response.request.method == "PUT" and target in response.url
    ) as sent:
        button.click()
    assert sent.value.ok
    assert sent.value.request.post_data_json["stop_reason"] == reason
    expect(field).to_have_count(0)
    panel.get_by_role("button", name="記録した停止理由を確認", exact=True).click()
    expect(panel.get_by_text("直近の停止理由：" + reason, exact=True)).to_be_visible()
    return sent.value.headers["x-request-id"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色")),
        pytest.param(390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色")),
        pytest.param(1440, "light", id="wide-light", marks=pytest.mark.case_detail("1440pxの明色")),
        pytest.param(1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色")),
    ],
)
def test_limited_stop_reason(portal_session: PortalSession, width: int, theme: str) -> None:
    """管理者・担当リーダーは理由を確認でき、監査担当も通常の保存とは別に確認する。"""
    api, page, capture = portal_session
    admin, owner, lead = (headers(api, role) for role in ("admin", "provider", "consumer"))
    _, asset, _ = approved(api, owner, lead)
    for key, name, kind, parent in (
        ("operations", "保守部", "department", ""),
        ("financial", "会計連携", "project", "operations"),
    ):
        path = "/api/workspace/units/" + key
        api.put(
            path, headers=admin, json={"name": name, "kind": kind, "parent": parent}
        ).raise_for_status()
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"unit_id": key, "subject": "consumer", "leader": True},
        ).raise_for_status()

    viewport = {"width": width, "height": 940}

    def enter(screen: Page, persona: str) -> None:
        screen.set_viewport_size(viewport)
        open_portal(api, screen, persona)
        screen.get_by_label("表示モード").select_option(theme)
        expect(screen.locator("html")).to_have_attribute("data-mode", theme)

    enter(page, "管理者")
    navigate(page, "APIカタログ")
    page.get_by_role("link", name="在庫", exact=True).click()
    panel = page.get_by_role("group", name="呼び出しの停止・再開")
    marker = "合成の商品版を定期保守する"
    request = confirm_stop(page, panel, "APIへのアクセスを一時停止", marker, asset + "/suspension")
    capture(page, "api-stop-reason", "管理者が対象の商品版の確定した停止理由を確認")
    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_response(
        lambda response: response.request.method == "PUT" and "suspended=false" in response.url
    ) as resumed:
        panel.get_by_role("button", name="APIへのアクセスを再開", exact=True).click()
    assert resumed.value.ok and resumed.value.request.post_data is None
    browser = page.context.browser
    assert browser is not None
    leader = browser.new_page()
    auditor = browser.new_page()
    try:
        enter(leader, "利用チーム")
        for label, key, name, reason, tag in (
            ("プロジェクト", "financial", "会計連携", "合成の会計連携を点検する", "project-stop-reason"),
            ("部署", "operations", "保守部", "合成の保守部で設備を切り替える", "department-stop-reason"),
        ):
            navigate(leader, label)
            leader.get_by_role("link", name=name, exact=True).click()
            settings = leader.get_by_role("region", name="利用設定", exact=True)
            confirm_stop(leader, settings, "利用を停止", reason, f"/workspace/units/{key}/state")
            capture(leader, tag, "担当する対象の停止理由を本人が確認")
        enter(auditor, "監査担当")
        navigate(auditor, "業務操作履歴")
        history = auditor.get_by_role("table", name="業務操作履歴一覧")
        row = history.get_by_role("row").filter(has_text=request)
        expect(row).to_be_visible()
        expect(auditor.get_by_text(marker, exact=False)).to_have_count(0)
        row.get_by_role("button", name="記録した停止理由を確認", exact=True).click()
        expect(row.get_by_text("停止理由：" + marker, exact=True)).to_be_visible()
        with auditor.expect_download() as saved:
            auditor.get_by_role("button", name="業務監査をダウンロードして保存", exact=True).click()
        assert saved.value.suggested_filename == "audit-log.jsonl"
        contents = saved.value.path().read_text()
        assert request in contents and marker not in contents
        capture(auditor, "restricted-audit-stop-reason", "監査担当が通常出力と別に理由を確認")
    finally:
        leader.close()
        auditor.close()


VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で担当プロジェクトの停止と再開を確認する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で担当プロジェクトの停止と再開を確認する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で担当プロジェクトの停止と再開を確認する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で担当プロジェクトの停止と再開を確認する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で担当プロジェクトの停止と再開を確認する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で担当プロジェクトの停止と再開を確認する。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_leader_stops_and_resumes_selected_project(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """同じ担当プロジェクトだけを停止して再開し、理由は確定した停止時だけ送る。"""
    api, page, _ = portal_session
    admin, leader = (headers(api, role) for role in ("admin", "consumer"))
    for identifier, title in (
        ("scene-logistics", "合成物流改善"),
        ("scene-neighbor", "合成別プロジェクト"),
    ):
        api.put(
            f"/api/workspace/units/{identifier}",
            headers=admin,
            json={"kind": "project", "name": title},
        ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "scene-logistics", "subject": "consumer", "leader": True},
    ).raise_for_status()
    actor = api.get("/api/me", headers=leader).raise_for_status().json()
    assert not actor["admin"] and actor["leads"] == ["scene-logistics"]

    def statuses() -> dict[str, bool]:
        units = api.get("/api/workspace", headers=admin).raise_for_status().json()["units"]
        return {
            row["id"]: row["stopped"]
            for row in units
            if row["id"] in {"scene-logistics", "scene-neighbor"}
        }

    page.set_viewport_size({"width": width, "height": 940})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "プロジェクト")
    page.get_by_role("link", name="合成物流改善", exact=True).click()
    expect(page.get_by_role("heading", name="合成物流改善", exact=True)).to_be_visible()
    expect(page.get_by_text("利用可能", exact=True)).to_be_visible()
    settings = page.get_by_role("region", name="利用設定", exact=True)
    expect(settings).to_contain_text("対象：このプロジェクトのAPI呼び出し")
    expect(settings).to_contain_text(
        "対象内の定期処理にも影響します。別の部署・プロジェクトの設定は変更しません。"
    )
    stop = settings.get_by_role("button", name="利用を停止", exact=True)
    expect(stop).to_be_enabled()
    assert statuses() == {"scene-logistics": False, "scene-neighbor": False}
    capture_scene(request.node, page, 449, 25, "leader", stop)
    capture_image(
        request.node,
        f"project-maintenance/{width}-{theme}",
        page,
        "project-before-stop",
        "担当プロジェクトと停止前の影響範囲",
    )

    target = "/workspace/units/scene-logistics/state"
    reason = "合成の定期保守"
    confirm_stop(page, settings, "利用を停止", reason, target)
    expect(page.get_by_text("利用停止中", exact=True)).to_be_visible()
    assert statuses() == {"scene-logistics": True, "scene-neighbor": False}
    resume = settings.get_by_role("button", name="利用を再開", exact=True)
    expect(resume).to_be_enabled()
    expect(settings.get_by_label("停止理由")).to_have_count(0)
    capture_scene(request.node, page, 449, 32, "leader", resume)
    capture_image(
        request.node,
        f"project-maintenance/{width}-{theme}",
        page,
        "project-awaits-resume",
        "同じ担当プロジェクトの停止中と再開操作",
    )

    with page.expect_response(
        lambda response: (
            response.request.method == "PUT" and urlsplit(response.url).path == "/api" + target
        )
    ) as resumed:
        page.once("dialog", lambda dialog: dialog.accept())
        resume.press("Enter")
    assert resumed.value.ok
    assert resumed.value.request.post_data_json == {"stopped": False}
    message = page.get_by_text("API利用を再開しました", exact=True)
    expect(message).to_be_visible()
    expect(page.get_by_text("利用可能", exact=True)).to_be_visible()
    expect(stop).to_be_enabled()
    assert statuses() == {"scene-logistics": False, "scene-neighbor": False}
    capture_scene(request.node, page, 449, 35.5, "leader", message)
    capture_image(
        request.node,
        f"project-maintenance/{width}-{theme}",
        page,
        "project-resumed",
        "同じ担当プロジェクトが利用可能に復帰",
    )
