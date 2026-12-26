"""申請前に選んだ対象・環境・承認経路を実画面で照合する。"""

from typing import Any
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import choose_view, navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


def test_application_summary_tracks_choices(
    portal_session: PortalSession, request: pytest.FixtureRequest
) -> None:
    """送信前の要約が選択に追従し、PCとスマートフォンで読めて、取消は申請しない。"""
    api, page, _ = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    form = {
        **FORM,
        "name": "倉庫在庫 API",
        "offers": {
            "sandbox": {"route": "provider"},
            "production": {"route": "custom", "steps": ["provider", "admin"]},
        },
    }
    url, asset = publish(api, owner, form)
    pending = (
        api.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "作成済みの共同申請"},
        )
        .raise_for_status()
        .json()
    )
    base = str(api.base_url).rstrip("/")
    posts: list[str] = []
    page.on(
        "request",
        lambda req: (
            posts.append(req.url) if req.method == "POST" and req.url.endswith("/requests") else None
        ),
    )
    open_portal(api, page, "利用チーム")
    page.goto(f"{base}/#/api/{asset['id']}")
    page.get_by_role("link", name="別の環境・申請対象を選ぶ", exact=True).click()
    expect(page.get_by_role("heading", name="利用申請", exact=True)).to_be_visible()
    summary = page.get_by_role("complementary", name="申請内容の確認")
    assert summary.count() == 1, "[apply-summary-present] 確定前の要約がある"

    def shown(field: str) -> str:
        return summary.locator("#application-summary-" + field).inner_text()

    project, target, environment = (
        page.locator("#" + field) for field in ("project", "grant-kind", "environment")
    )
    submit = page.get_by_role("button", name="申請する", exact=True)
    project.select_option("finance")
    choose_view(page, "grant-kind", "project")
    environment.select_option("sandbox")
    assert shown("product") == form["name"]
    assert shown("project") == "finance"
    assert shown("target") == "プロジェクト全員"
    assert shown("environment") == "基本版（検証）"
    assert shown("approval") == "提供者が承認"
    expect(submit).to_be_hidden()
    expect(page.get_by_text("承認待ち", exact=True)).to_be_visible()

    toggle = target if target.is_visible() else page.locator("#grant-kind-tab-personal")
    toggle.focus()
    choose_view(page, "grant-kind", "personal")
    assert shown("target") == "自分だけ", "[apply-summary-current-target] 同じ画面で対象の変更を反映する"
    expect(toggle).to_be_focused()
    expect(submit).to_be_visible()
    project.select_option(label="個人ワークスペース")
    expect(target).to_be_disabled()
    assert shown("project") == "個人ワークスペース" and shown("target") == "自分だけ"
    expect(submit).to_be_visible()
    project.select_option("finance")
    expect(target).to_be_enabled()
    expect(toggle).to_be_enabled()
    environment.select_option("production")
    assert shown("environment") == "本番"
    assert shown("approval") == "提供プロジェクトのメンバー → 管理者"
    page.locator("#reason").fill("棚卸し対象を確認する")
    fields = page.locator(".application-fields")
    surfaces = {"light": "rgb(255, 255, 255)", "dark": "rgb(27, 36, 53)"}
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 900})
        for mode, surface in surfaces.items():
            page.get_by_role("combobox", name="表示モード").select_option(mode)
            expect(summary).to_have_css("background-color", surface)
            expect(summary).to_be_visible()
            expect(page.locator("#reason")).to_have_value("棚卸し対象を確認する")
            assert page.evaluate("document.documentElement.scrollWidth") == width
            form_rect, review, action = (node.bounding_box() for node in (fields, summary, submit))
            assert form_rect and review and action
            if width == 1440:
                assert form_rect["x"] + form_rect["width"] <= review["x"]
                assert abs(form_rect["y"] - review["y"]) <= 1
            else:
                assert form_rect["y"] < review["y"] < action["y"], (
                    "[apply-summary-mobile-order] 入力、確認、送信は上から順に表示する"
                )
                assert abs(form_rect["x"] - review["x"]) <= 1
            capture_image(
                request.node, "application-summary", page, f"review-{width}-{mode}", "送信前の申請内容"
            )
    cancel = page.get_by_role("link", name="APIの詳細に戻る", exact=True)
    cancel.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(f"{base}/#/api/{asset['id']}")
    expect(
        page.get_by_role("heading", name=form["name"], level=1), "[apply-summary-cancel-focus]"
    ).to_be_focused()
    assert not posts
    rows = (
        api.get("/api/requests", headers=user, params={"asset_id": asset["id"]})
        .raise_for_status()
        .json()
    )
    assert {row["id"] for row in rows} == {pending["id"]}


def test_application_summary_distinguishes_projects(portal_session: PortalSession) -> None:
    """同じAPIでも、承認待ちと重ならない所属先・環境だけを選び、その組に申請する。"""
    api, page, capture = portal_session
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    for key in ("finance-stock", "finance-stock-other"):
        api.put(
            f"/api/workspace/units/{key}",
            headers=admin,
            json={"kind": "project", "name": key},
        ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance-stock", "subject": "consumer"},
    ).raise_for_status()
    url, asset = publish(api, owner, FORM)
    pending = (
        api.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "既存の棚卸し"},
        )
        .raise_for_status()
        .json()
    )
    open_portal(api, page, "利用チーム")
    base = str(api.base_url).rstrip("/")
    page.goto(f"{base}/#/api/{asset['id']}")
    page.get_by_role("link", name="別の環境・申請対象を選ぶ", exact=True).click()
    project, target, environment = (
        page.locator("#" + field) for field in ("project", "grant-kind", "environment")
    )
    expect(project.locator('option[value="finance-stock"]')).to_have_count(1)
    expect(project.locator('option[value="finance-stock-other"]')).to_have_count(0)
    submit = page.get_by_role("button", name="申請する", exact=True)
    for width, height in ((1440, 900), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for mode in ("light", "dark"):
            page.get_by_label("表示モード").select_option(mode)
            expect(page.locator("html")).to_have_attribute("data-mode", mode)
            project.select_option("finance")
            choose_view(page, "grant-kind", "project")
            environment.select_option("sandbox")
            expect(submit).to_be_hidden()
            expect(page.get_by_text("承認待ち", exact=True)).to_be_visible()
            environment.select_option("production")
            expect(submit).to_be_visible()
            expect(page.locator("#application-summary-environment")).to_have_text("本番")
            environment.select_option("sandbox")
            expect(submit).to_be_hidden()
            project.select_option("finance-stock")
            expect(submit).to_be_visible()
            for field, value in (
                ("product", FORM["name"]),
                ("project", "finance-stock"),
                ("target", "プロジェクト全員"),
                ("environment", "基本版（検証）"),
            ):
                expect(page.locator("#application-summary-" + field)).to_have_text(value)
            capture(page, f"project-review-{width}-{mode}", "既存申請とは別の所属先を確定前に表示")
    page.locator("#reason").fill("新しい棚卸し")
    endpoint = base + url + "/requests"
    with page.expect_response(lambda res: res.url == endpoint and res.request.method == "POST") as saved:
        submit.click()
    assert saved.value.status == 201
    result = saved.value.json()
    expect(page).to_have_url(f"{base}/#/mine")
    expect(page.get_by_role("row").filter(has_text="新しい棚卸し")).to_contain_text(
        "finance-stock · 検証"
    )
    rows = (
        api.get("/api/requests", headers=user, params={"asset_id": asset["id"]})
        .raise_for_status()
        .json()
    )
    assert {(r["id"], r["project"], r["environment"], r["subject"], r["status"]) for r in rows} == {
        (pending["id"], "finance", "sandbox", None, "pending"),
        (result["id"], "finance-stock", "sandbox", None, "pending"),
    }
    capture(page, "project-submitted", "選んだ所属先だけに申請が追加された状態")


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("390px・明色で確認する。")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390px・暗色で確認する。")
        ),
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅・明色で確認する。")
        ),
        pytest.param(
            1440, "dark", id="desktop-dark", marks=pytest.mark.case_detail("通常幅・暗色で確認する。")
        ),
    ],
)
def test_application_consent_is_isolated_by_environment(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """別の環境の同意を流用せず、選んだ環境の回答だけで一件を申請できる。"""
    api, page, capture = portal_session
    user = headers(api, "consumer")
    form = {
        **FORM,
        "offers": {
            "sandbox": {
                "route": "provider",
                "terms": "検証の同意文A",
                "fields": [{"label": "回答A", "required": True}],
            },
            "production": {
                "route": "provider",
                "terms": "本番の同意文B",
                "fields": [{"label": "回答B", "required": True}],
            },
        },
    }
    path, asset = publish(api, headers(api, "provider"), form)
    base = str(api.base_url).rstrip("/")
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("combobox", name="表示モード").select_option(mode)
    page.goto(f"{base}/#/api/{asset['id']}")
    page.get_by_role("link", name="利用申請へ進む", exact=True).click()
    expected_version = (
        api.get(path, headers=user).raise_for_status().json()["offers"]["production"]["version"]
    )
    environment = page.locator("#environment")
    environment.select_option("sandbox")
    agree_a, agree_b = page.locator("#agree-sandbox"), page.locator("#agree-production")
    answer_a, answer_b = page.locator("#answer-sandbox-0"), page.locator("#answer-production-0")
    answer_a.fill("別環境の合成回答")
    agree_a.check()
    page.locator("#reason").fill("合成試験の利用目的")
    environment.select_option("production")
    expect(agree_a).to_be_hidden()
    expect(agree_b).not_to_be_checked()
    expect(page.get_by_text("本番の同意文B", exact=True)).to_be_visible()
    expect(page.locator("#application-summary-environment")).to_have_text("本番")
    answer_b.fill("選択環境の合成回答")
    requests: list[dict[str, object]] = []
    endpoint = base + path + "/requests"
    page.on(
        "request",
        lambda req: (
            requests.append(req.post_data_json) if req.method == "POST" and req.url == endpoint else None
        ),
    )
    button = page.get_by_role("button", name="申請する", exact=True)
    button.click()
    expect(agree_b).to_have_attribute("aria-invalid", "true")
    expect(agree_b).to_be_focused()
    expect(agree_b).to_have_attribute("aria-describedby", "agree-production-error")
    expect(page.locator("#agree-production-error")).to_have_text("利用規約への同意が必要です")
    assert not requests, "[application-no-cross-environment-consent]"
    assert (
        api.get("/api/requests", params={"asset_id": asset["id"]}, headers=user)
        .raise_for_status()
        .json()
        == []
    )
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(page, "environment-consent-blocked", "検証の同意は本番に引き継がれず、同意欄に戻る")
    environment.select_option("sandbox")
    expect(agree_a).to_be_checked()
    expect(answer_a).to_have_value("別環境の合成回答")
    environment.select_option("production")
    expect(agree_b).not_to_be_checked()
    expect(answer_b).to_have_value("選択環境の合成回答")
    expect(page.locator("#reason")).to_have_value("合成試験の利用目的")
    agree_b.check()
    with page.expect_response(lambda res: res.url == endpoint and res.request.method == "POST") as event:
        button.click()
    assert event.value.status == 201
    receipt = event.value.json()
    assert len(requests) == 1
    payload = requests[0]
    assert payload["environment"] == "production" and payload["terms_accepted"] is True
    assert payload["answers"] == {"回答B": "選択環境の合成回答"}
    assert payload["offer_version"] == receipt["application"]["version"] == expected_version
    assert receipt["application"]["terms"] == "本番の同意文B"
    listed = (
        api.get("/api/requests", params={"asset_id": asset["id"]}, headers=user)
        .raise_for_status()
        .json()
    )
    assert [(row["id"], row["environment"]) for row in listed] == [(receipt["id"], "production")]

    expect(page).to_have_url(f"{base}/#/mine")
    expect(page.get_by_role("row").filter(has_text="合成試験の利用目的")).to_contain_text(
        "finance · 本番"
    )
    capture(page, "environment-consent-saved", "同意した環境だけに申請が保存された")


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("390px・明色で確認する。")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390px・暗色で確認する。")
        ),
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅・明色で確認する。")
        ),
        pytest.param(
            1440, "dark", id="desktop-dark", marks=pytest.mark.case_detail("通常幅・暗色で確認する。")
        ),
    ],
)
def test_application_blocks_only_matching_approved_personal_target(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """利用中の個人申請と同じ組だけを送信不可にし、別の対象の一件だけを保存する。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    url, asset = publish(api, owner, FORM)
    me = api.get("/api/me", headers=user).raise_for_status().json()
    workspace = me["personal_project"]
    endpoint = url + "/requests"

    def listed() -> dict[str, dict[str, Any]]:
        rows = (
            api.get("/api/requests", headers=user, params={"asset_id": asset["id"]})
            .raise_for_status()
            .json()
        )
        return {row["id"]: row for row in rows}

    for project_id, env in (("finance", "sandbox"), (workspace, "production")):
        row = (
            api.post(
                endpoint,
                headers=user,
                json={
                    "project": project_id,
                    "personal": True,
                    "environment": env,
                    "reason": "既に承認された個人の利用",
                },
            )
            .raise_for_status()
            .json()
        )
        api.post(
            "/api/requests/" + row["id"],
            headers=owner,
            json={"action": "approve", "reason": "用途を確認", "revision": row["revision"]},
        ).raise_for_status()
    before = listed()
    assert {(r["project"], r["environment"], r["subject"], r["status"]) for r in before.values()} == {
        ("finance", "sandbox", me["subject"], "approved"),
        (workspace, "production", me["subject"], "approved"),
    }
    assert len(before) == 2
    sent: list[tuple[str, dict[str, object]]] = []

    def record(req: Request) -> None:
        path = urlsplit(req.url).path
        if req.method == "POST" and path.startswith("/api/apis/") and path.endswith("/requests"):
            sent.append((path, req.post_data_json))

    page.on("request", record)
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "APIカタログ")
    page.get_by_role("link", name=FORM["name"], exact=True).click()
    page.get_by_role("link", name="別の環境・申請対象を選ぶ", exact=True).click()
    expect(page.get_by_role("heading", name="利用申請", exact=True)).to_be_visible()
    project, target, environment = (
        page.locator("#" + field) for field in ("project", "grant-kind", "environment")
    )
    status = page.locator("#application-status")
    purpose = page.get_by_label("利用目的")
    submit = page.get_by_role("button", name="申請する", exact=True)

    project.select_option("finance")
    environment.select_option("sandbox")
    choose_view(page, "grant-kind", "personal")
    expect(status, "[apply-approved-on-team]").to_have_text("利用中")
    expect(status).to_be_visible()
    expect(submit, "[apply-approved-on-team-no-submit]").to_be_hidden()
    expect(purpose).to_be_hidden()
    capture(page, "approved-personal-on-team", "所属内の本人と検証が利用中のため、同じ組は送信できない")

    environment.select_option("production")
    expect(submit, "[apply-other-environment-remains]").to_be_visible()
    expect(status).to_be_hidden()
    project.select_option(workspace)
    expect(target).to_be_disabled()
    expect(target).to_have_value("personal")
    expect(status, "[apply-approved-personal-workspace]").to_have_text("利用中")
    expect(status).to_be_visible()
    expect(submit, "[apply-approved-personal-workspace-no-submit]").to_be_hidden()
    expect(purpose).to_be_hidden()
    capture(
        page,
        "approved-personal-workspace",
        "個人ワークスペースと本番が利用中のため、同じ組は送信できない",
    )

    environment.select_option("sandbox")
    expect(submit, "[apply-other-workspace-environment-remains]").to_be_visible()
    expect(status).to_be_hidden()
    project.select_option("finance")
    choose_view(page, "grant-kind", "project")
    expect(submit, "[apply-shared-target-remains]").to_be_visible()
    expect(status).to_be_hidden()
    expect(page.locator("#application-summary-target")).to_have_text("プロジェクト全員")
    expect(page.locator("#application-summary-environment")).to_have_text("基本版（検証）")
    reason = "別の対象に共有で申請する"
    purpose.fill(reason)
    assert not sent, "[apply-approved-targets-no-post]"
    assert listed() == before, "[apply-approved-targets-records-unchanged]"
    capture(
        page,
        "nonmatching-shared-target",
        "同じ商品と環境でも、別の申請対象であるプロジェクト全員は送信できる",
    )

    with page.expect_response(
        lambda res: urlsplit(res.url).path == endpoint and res.request.method == "POST"
    ) as saved:
        submit.click()
    assert saved.value.status == 201
    result = saved.value.json()
    assert len(sent) == 1 and sent[0][0] == endpoint
    payload = sent[0][1]
    assert (payload["project"], payload["personal"], payload["environment"], payload["reason"]) == (
        "finance",
        False,
        "sandbox",
        reason,
    )
    assert (result["project"], result["subject"], result["environment"], result["status"]) == (
        "finance",
        None,
        "sandbox",
        "pending",
    )
    after = listed()
    assert set(after) == set(before) | {result["id"]}
    assert {key: after[key] for key in before} == before, "[apply-approved-targets-not-overwritten]"
    row = page.get_by_role("table", name="自分の申請").get_by_role("row").filter(has_text=reason)
    expect(row).to_contain_text("finance · 検証")
    expect(row).to_contain_text("プロジェクト申請")
    expect(row.get_by_text("承認待ち", exact=True)).to_be_visible()
    capture(page, "nonmatching-shared-saved", "利用中の二件を残し、共有の一件だけを承認待ちで保存")
