"""管理者と提供者が図で組み立てた経路を保存して再表示する。"""

import json
import os
import re
from urllib.parse import unquote, urlsplit

import httpx
import pytest
from playwright.sync_api import Request, expect, sync_playwright

from tests.e2e.browser.test_publication_policy_snapshot import approve_publication
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import FORM, SPEC, headers
from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_scene
from tests.support.video import detail as video_detail

VIEWPORTS = (
    pytest.param(
        390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色で経路を操作する。")
    ),
    pytest.param(
        390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色で経路を操作する。")
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("1280pxの明色で経路を操作する。"),
    ),
    pytest.param(
        1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("1280pxの暗色で経路を操作する。")
    ),
    pytest.param(
        1440, "light", id="wide-light", marks=pytest.mark.case_detail("1440pxの明色で経路を操作する。")
    ),
    pytest.param(
        1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色で経路を操作する。")
    ),
)


@pytest.mark.parametrize(("width", "mode"), VIEWPORTS)
def test_unsaved_parallel_publication_convergence(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """環境を限定しない二つの審査が合流する順序を、管理者が保存せずに確認する。"""
    api, page, _ = portal_session
    admin = headers(api, "admin")
    for key, name in (
        ("review-quality", "品質管理"),
        ("review-security", "セキュリティ"),
        ("review-release", "公開責任者"),
    ):
        api.put(
            "/api/workspace/units/" + key,
            headers=admin,
            json={"name": name, "kind": "project"},
        ).raise_for_status()
    endpoint = "/api/publication-policy"
    baseline = api.get(endpoint, headers=admin).raise_for_status().json()
    page.set_viewport_size({"width": width, "height": 940})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード", exact=True).select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    writes: list[tuple[str, str]] = []

    def observe(out: Request) -> None:
        path = urlsplit(out.url).path
        if path.startswith("/api/") and out.method in {"PUT", "POST", "PATCH", "DELETE"}:
            writes.append((out.method, path))

    page.on("request", observe)
    navigate(page, "自分の対応待ち")
    page.get_by_role("link", name="公開条件・承認経路を編集", exact=True).press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/inbox?settings=publication")
    page.get_by_label("公開承認の編集方法", exact=True).select_option("flow")
    assignee = page.get_by_label("この段階の承認担当")
    stage = page.get_by_label("編集する段階")
    parents = page.get_by_label("先行段階", exact=False)
    condition = page.get_by_label("実行条件")

    assignee.select_option("member/review-quality")
    page.get_by_role("button", name="選択段階と並列に追加", exact=True).press("Enter")
    assignee.select_option("member/review-security")
    page.get_by_role("button", name="選択段階の次に追加", exact=True).press("Enter")
    assignee.select_option("unit/review-release")
    parents.select_option(["0", "1"])
    expect(parents).to_have_values(["0", "1"])
    stage.select_option("1")
    expect(assignee).to_have_value("member/review-security")
    expect(condition).to_have_value("")
    expect(parents).to_have_values([])
    expect(page.get_by_role("button", name="提供ガイドラインと承認順を保存")).to_be_enabled()

    diagram = page.locator("#publication-diagram")
    expect(diagram).to_be_visible()
    data = page.locator("#publication-flow").get_attribute("data-flow")
    assert data is not None
    nodes = json.loads(data)
    assert [(node["reviewer"], node["after"], node.get("when")) for node in nodes] == [
        ("member/review-quality", [], None),
        ("member/review-security", [], None),
        ("unit/review-release", [0, 1], None),
    ], "[publication-unconditional-convergence]"
    source = diagram.get_attribute("src")
    assert source is not None
    svg = unquote(source)
    for label in ("品質管理", "セキュリティ", "公開責任者", "常に実行", "全承認で完了"):
        assert label in svg
    assert svg.count("<path ") == 5
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if width == 390:
        settings = page.locator("#publication-flow .flow-stage-settings")
        graph_box, settings_box = diagram.bounding_box(), settings.bounding_box()
        assert graph_box and settings_box
        assert graph_box["y"] + graph_box["height"] <= settings_box["y"]
    assert not writes
    assert api.get(endpoint, headers=admin).raise_for_status().json() == baseline
    capture_scene(request.node, page, 453, 8.5, "admin", diagram)
    capture_image(
        request.node,
        f"approval/{request.node.callspec.id}",
        page,
        "unconditional-convergence",
        "未保存の全環境並列審査と合流",
    )


@pytest.mark.parametrize(("width", "mode"), VIEWPORTS)
def test_design_review_flow(tmp_path, request, width, mode):
    """図と設定の同期・キーボード削除と、並列・合流・条件の保存と再読込を確認する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(
            base_url=url, viewport={"width": width, "height": 940}, color_scheme=mode
        )
        admin = headers(page.request, "admin")
        for identifier, name in (
            ("review-quality", "品質管理"),
            ("review-security", "セキュリティ"),
            ("review-release", "公開責任者"),
        ):
            unit = page.request.put(
                f"{url}/api/workspace/units/{identifier}",
                headers=admin,
                data={"name": name, "kind": "project", "parent": ""},
            )
            assert unit.ok
        department = page.request.put(
            f"{url}/api/workspace/units/review-trial-dept",
            headers=admin,
            data={"name": "公開試行の所属", "kind": "department", "parent": ""},
        )
        assert department.ok
        reviewer = page.request.post(
            f"{url}/api/members",
            headers=admin,
            data={
                "email": "quality-approver@example.test",
                "full_name": "品質担当の試験利用者",
                "role": "consumer",
                "project": "review-quality",
            },
        )
        assert reviewer.ok
        page.goto(url)
        page.get_by_role("button", name="管理者", exact=True).click()
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        navigate(page, "自分の対応待ち")
        expect(page.get_by_role("heading", name="タスクボード", exact=True)).to_be_visible()
        entry = page.get_by_role("link", name="公開条件・承認経路を編集", exact=True)
        expect(entry).to_be_visible()
        video_detail("open-flow", entry)
        if width == 390:
            page.set_viewport_size({"width": 320, "height": 940})
            scope = page.get_by_label("審査タスクの表示")
            expect(scope).to_be_visible()
            entry_box, scope_box = entry.bounding_box(), scope.bounding_box()
            assert entry_box and scope_box
            assert scope_box["y"] - entry_box["y"] - entry_box["height"] >= 12
            page.set_viewport_size({"width": width, "height": 940})
        with page.expect_response(lambda res: res.url == url + "/api/publication-policy") as loaded:
            entry.press("Enter")
        assert loaded.value.ok
        expect(page).to_have_url(url + "/#/inbox?settings=publication")
        saved_revision = page.locator("#publication-saved-revision")
        expect(saved_revision).to_contain_text("保存済みの設定")
        expect(page.get_by_label("提供ガイドライン", exact=True)).to_be_visible()
        method = page.get_by_label("公開承認の編集方法")
        expect(method).to_be_visible()
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        expect(page.locator("#publication-who option[value='member/supply']")).to_have_count(1)
        capture_scene(request.node, page, 453, 0, "admin", method)
        capture_image(
            request.node, "approval", page, "review-policy-before", "並列を追加する前の公開承認設定"
        )
        page.get_by_label("公開承認の編集方法").select_option("flow")
        panes = page.locator("#publication-flow > div").evaluate_all(
            "(columns) => columns.map(column => column.getBoundingClientRect().toJSON())"
        )
        diagram, settings = panes
        assert diagram["width"] > 0 and settings["width"] > 0
        if width >= 1100:
            assert diagram["right"] < settings["left"] and abs(diagram["top"] - settings["top"]) < 1
        else:
            assert abs(diagram["left"] - settings["left"]) < 1 and diagram["bottom"] <= settings["top"]
        page.get_by_label("この段階の承認担当").select_option("member/review-quality")
        page.get_by_role("button", name="選択段階と並列に追加").press("Enter")
        page.get_by_label("この段階の承認担当").select_option("member/review-security")
        expect(page.get_by_label("編集する段階").locator("option")).to_have_count(2)
        expect(page.get_by_label("先行段階", exact=False)).to_have_values([])
        capture_scene(
            request.node,
            page,
            453,
            3.5,
            "admin",
            page.get_by_role("button", name="選択段階と並列に追加"),
        )
        page.get_by_label("実行条件").select_option("environment")
        page.get_by_label("比較値", exact=False).fill("production")
        page.get_by_role("button", name="選択段階の次に追加").press("Enter")
        page.get_by_label("この段階の承認担当").select_option("unit/review-release")
        page.get_by_label("先行段階", exact=False).select_option(["0", "1"])
        expect(page.get_by_label("先行段階", exact=False)).to_have_values(["0", "1"])
        capture_image(
            request.node,
            f"approval/{request.node.callspec.id}",
            page,
            "conditional-convergence-before-trial",
            "本番に限定した並列段階の合流。全環境を対象にするデモ場面とは別の試験。",
        )
        before_trial = saved_revision.inner_text()
        writes: list[tuple[str, str]] = []

        def remember_edit(request) -> None:
            if "/api/" in request.url and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                writes.append((request.method, request.url.partition("?")[0]))

        page.on("request", remember_edit)
        page.get_by_text("この承認フローを試す", exact=True).press("Enter")
        page.locator("#publication-trial-applicant").select_option("provider")
        page.locator("#publication-trial-owner").select_option("supply")
        page.locator("#publication-trial-department").select_option("review-trial-dept")
        environment = page.locator("#publication-trial-env")
        button = page.get_by_role("button", name="経路と担当者を確認")
        result = page.locator("#publication-trial-result")
        for env_name, security_state, scene in (
            ("sandbox", "skipped", 12),
            ("production", "ready", 17.5),
        ):
            environment.select_option(env_name)
            with page.expect_response(f"{url}/api/review-flow-trial") as trial:
                button.press("Enter")
            response = trial.value
            assert response.ok
            payload = response.request.post_data_json
            assert (
                payload["publication"],
                payload["applicant"],
                payload["owner"],
                payload["project"],
                payload["department"],
                payload["environment"],
            ) == (True, "provider", "supply", "supply", "review-trial-dept", env_name)
            assert response.json() == [
                {"state": "ready", "recipients": ["品質担当の試験利用者"], "undisclosed": 0},
                {"state": security_state, "recipients": [], "undisclosed": 0},
                {"state": "waiting", "recipients": [], "undisclosed": 0},
            ]
            expect(result).to_contain_text("品質担当の試験利用者")
            expect(result).to_contain_text("公開責任者のリーダー（未到達）")
            if security_state == "skipped":
                expect(result).to_contain_text("セキュリティのメンバー（誰か1人）（条件対象外）")
            else:
                expect(result).to_contain_text("セキュリティのメンバー（誰か1人）（承認待ち）")
                expect(result).to_contain_text("対象環境 ＝ production　担当者がいません")
            capture_scene(request.node, page, 453, scene, "admin", button)
        page.remove_listener("request", remember_edit)
        assert writes == [("POST", url + "/api/review-flow-trial")] * 2
        expect(saved_revision).to_have_text(before_trial)
        page.get_by_role("button", name="提供ガイドラインと承認順を保存").press("Enter")
        confirmation = page.get_by_text("提供ガイドラインと公開承認の順番を保存しました", exact=True)
        expect(confirmation).to_be_visible()
        capture_scene(request.node, page, 453, 22.5, "admin", confirmation)
        page.reload()
        expect(page.get_by_label("公開承認の編集方法")).to_have_value("flow")
        expect(saved_revision).not_to_have_text(before_trial)
        page.get_by_label("編集する段階").select_option("2")
        expect(page.get_by_label("先行段階", exact=False)).to_have_values(["0", "1"])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            "[review-editor-viewport]"
        )
        capture_image(
            request.node,
            "approval",
            page,
            "review-policy-persisted",
            "再読込して先行段階を確認した公開承認設定",
        )
        capture_image(
            request.node,
            "approval",
            page.locator("#publication-flow"),
            "approval-graph",
            "保存した本番用の並列承認と全件合流",
        )
        stage = page.get_by_label("編集する段階")
        image = page.locator("#publication-diagram")
        merged_diagram = image.get_attribute("src")
        assert merged_diagram is not None
        for label in ("品質管理", "セキュリティ", "公開責任者"):
            assert label in unquote(merged_diagram)
        expect(page.get_by_label("この段階の承認担当")).to_have_value("unit/review-release")
        # 先頭の並列段階を図から選び、編集欄が追従することを確認する。
        image.click(position={"x": 110, "y": 70})
        expect(stage).to_have_value("0")
        expect(page.get_by_label("この段階の承認担当")).to_have_value("member/review-quality")
        expect(image).not_to_have_attribute("src", merged_diagram)
        first_diagram = image.get_attribute("src")
        stage.press("ArrowDown")
        expect(stage).to_have_value("1")
        expect(image).not_to_have_attribute("src", first_diagram or "")
        expect(page.get_by_label("この段階の承認担当")).to_have_value("member/review-security")
        expect(page.get_by_label("実行条件")).to_have_value("environment")
        expect(page.get_by_label("比較値", exact=False)).to_have_value("production")
        # 中間段階をキーボードから削除。旧先行の片方だけが残り、後続を誤って孤立させない。
        page.get_by_role("button", name="選択段階を削除").press("Enter")
        expect(stage.locator("option"), "[review-editor-keyboard-remove-stage]").to_have_count(2)
        expect(stage).to_have_value("1")
        expect(page.get_by_label("先行段階", exact=False)).to_have_values(["0"])
        expect(page.get_by_label("実行条件")).to_have_value("")
        expect(image).not_to_have_attribute("src", merged_diagram)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            "[review-editor-keyboard-viewport]"
        )
        owner = browser.new_page(viewport={"width": width, "height": 940}, color_scheme=mode)
        response = owner.request.post(url + "/api/demo/provider").json()
        item = owner.request.post(
            url + "/api/apis", headers={"Authorization": "Bearer " + response["access_token"]}, data=FORM
        ).json()
        owner.goto(url)
        owner.get_by_role("button", name="提供チーム", exact=True).click()
        owner.get_by_label("表示モード").select_option(mode)
        expect(owner.locator("html")).to_have_attribute("data-mode", mode)
        owner.goto(url + "/#/tasks")
        expect(owner.get_by_role("heading", name="タスクボード", exact=True)).to_be_visible()
        expect(owner.get_by_role("link", name="公開条件・承認経路を編集", exact=True)).to_have_count(0)
        owner.goto(url + "/#/inbox?settings=publication")
        expect(owner.get_by_role("heading", name="届いた申請", exact=True)).to_be_visible()
        expect(owner.get_by_label("公開承認の編集方法")).to_have_count(0)
        navigate(owner, "提供するAPI")
        owner.get_by_role("link", name="在庫", exact=True).click()
        owner.get_by_role("button", name="内容を編集").click()
        expect(owner.locator("#app")).not_to_have_attribute("aria-busy", "true")
        owner.on(
            "dialog",
            lambda dialog: (
                dialog.accept(dialog.default_value) if dialog.type == "prompt" else dialog.accept()
            ),
        )
        owner.locator("#approval-summary").click()
        editor = owner.locator(".offer-editor").first
        editor.locator("summary").first.click()
        editor.get_by_label("承認フロー", exact=True).select_option("flow")
        editor.get_by_role("button", name="選択段階と並列に追加").press("Enter")
        editor.get_by_label("この段階の承認担当").select_option("admin")
        with owner.expect_response(
            lambda res: res.request.method == "PUT" and "/api/apis/" in res.url
        ) as response_info:
            owner.get_by_role("button", name="変更を保存", exact=True).click()
        assert response_info.value.ok
        expect(owner.get_by_role("heading", name="在庫", exact=True)).to_be_visible()
        saved = owner.request.get(
            url + "/api/apis/" + item["id"],
            headers={"Authorization": "Bearer " + response["access_token"]},
        ).json()["offers"]["sandbox"]
        assert saved["route"] == "flow" and [n["after"] for n in saved["flow"]] == [[], []]
        browser.close()


@pytest.mark.parametrize(("width", "mode"), VIEWPORTS)
def test_provider_previews_unsaved_review(tmp_path, request, width, mode):
    """未保存の利用審査を試し、条件・先行段階・担当候補と申請者本人の除外を確かめる。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(
            base_url=url, viewport={"width": width, "height": 940}, color_scheme=mode
        )
        admin = headers(page.request, "admin")
        provider = headers(page.request, "provider")
        department = page.request.put(
            url + "/api/workspace/units/trial-dept",
            headers=admin,
            data={"name": "試行部署", "kind": "department", "parent": ""},
        )
        assert department.ok
        lead = page.request.post(
            url + "/api/members",
            headers=admin,
            data={
                "full_name": "棚卸リーダー",
                "email": "stock-reviewer@example.org",
                "role": "consumer",
                "project": "finance",
            },
        )
        assert lead.ok
        assignment = page.request.put(
            url + "/api/workspace/memberships",
            headers=admin,
            data={"subject": lead.json()["subject"], "unit_id": "trial-dept", "leader": True},
        )
        assert assignment.ok
        publication = page.request.get(url + "/api/publication-policy", headers=admin).json()
        item = page.request.post(
            url + "/api/apis",
            headers=provider,
            data={**FORM, "offers": {"sandbox": {"route": "provider"}, "production": {"route": "auto"}}},
        )
        assert item.ok
        product_id = item.json()["id"]
        product_url = url + "/api/apis/" + product_id
        initial = page.request.get(product_url, headers=provider).json()["offers"]
        assert {key: value["route"] for key, value in initial.items()} == {
            "sandbox": "provider",
            "production": "auto",
        }
        requests_url = url + "/api/requests"
        request_params = {"asset_id": product_id, "incoming": "true"}
        initial_requests = page.request.get(requests_url, params=request_params, headers=provider)
        assert initial_requests.ok and initial_requests.json() == []
        page.goto(url)
        page.get_by_role("button", name="提供チーム", exact=True).click()
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        navigate(page, "提供するAPI")
        page.get_by_role("link", name="在庫", exact=True).click()
        page.get_by_role("button", name="内容を編集").click()
        page.locator("#approval-summary").click()
        editor = page.locator(".offer-editor").filter(has=page.locator("#offer-sandbox-route"))
        editor.locator("summary").first.click()
        editor.get_by_label("承認フロー", exact=True).select_option("flow")
        editor.get_by_role("button", name="選択段階と並列に追加").press("Enter")
        editor.get_by_label("この段階の承認担当").select_option("admin")
        editor.get_by_label("実行条件").select_option("department")
        editor.get_by_label("比較値", exact=False).fill("trial-dept")
        editor.get_by_text("この承認フローを試す", exact=True).press("Enter")
        scenario = editor.locator("details[data-flow-trial]")
        trial = scenario.get_by_role("status")
        button = scenario.get_by_role("button", name="経路と担当者を確認")
        scenario.get_by_label("申請者", exact=True).select_option("provider")
        scenario.get_by_label("申請元プロジェクト").select_option("supply")
        scenario.get_by_label("対象環境").select_option("sandbox")
        button.press("Enter")
        expect(trial, "[review-trial-condition-excluded]").to_contain_text("2. 管理者（条件対象外）")
        scenario.get_by_label("想定する所属部署").select_option("trial-dept")
        with page.expect_response(lambda res: res.url.endswith("/api/review-flow-trial")) as trial_call:
            button.press("Enter")
        response = trial_call.value
        assert response.ok
        payload = response.request.post_data_json
        assert (payload["publication"], payload["applicant"], payload["owner"]) == (
            False,
            "provider",
            "supply",
        )
        assert (payload["department"], payload["project"], payload["environment"]) == (
            "trial-dept",
            "supply",
            "sandbox",
        )
        assert payload["flow"][1]["when"]["field"] == "department"
        assert response.json()[1] == {"state": "ready", "recipients": [], "undisclosed": 1}
        expect(trial, "[review-trial-candidate-count]").to_contain_text("閲覧範囲外の候補 1人")
        expect(trial).to_contain_text("申請者の所属部署 ＝ trial-dept")
        expect(trial).to_contain_text(
            "1. 提供プロジェクトのメンバー（承認待ち） 条件指定なし　担当者がいません"
        )
        assert page.request.get(product_url, headers=provider).json()["offers"] == initial
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            "[review-editor-viewport]"
        )
        shot_group = "approval" if (width, mode) == (1440, "light") else f"approval/trial-{width}-{mode}"
        capture_image(
            request.node, shot_group, page, "unsaved-access-review", "未保存の利用審査を試行した結果"
        )

        selected = editor.get_by_label("編集する段階")
        reviewer = editor.get_by_label("この段階の承認担当")
        selected.select_option("0")
        reviewer.select_option("department")
        selected.select_option("1")
        reviewer.select_option("provider")
        editor.get_by_label("先行段階", exact=False).select_option(["0"])
        expect(trial).to_have_text("")
        with page.expect_response("**/api/review-flow-trial") as chained:
            button.press("Enter")
        assert chained.value.ok
        assert [n["after"] for n in chained.value.request.post_data_json["flow"]] == [[], [0]]
        assert chained.value.json() == [
            {"state": "ready", "recipients": [], "undisclosed": 1},
            {"state": "waiting", "recipients": [], "undisclosed": 0},
        ]
        expect(trial).to_contain_text(
            "1. 申請者の所属部署の上長（承認待ち） 条件指定なし　閲覧範囲外の候補 1人"
        )
        expect(trial).to_contain_text(
            "2. 提供プロジェクトのメンバー（未到達） 申請者の所属部署 ＝ trial-dept、先行段階 1　担当者がいません"
        )
        expect(trial).not_to_contain_text("棚卸リーダー")
        assert page.request.get(product_url, headers=provider).json()["offers"] == initial
        assert page.request.get(url + "/api/publication-policy", headers=admin).json() == publication
        remaining = page.request.get(requests_url, params=request_params, headers=provider)
        assert remaining.ok and remaining.json() == initial_requests.json()
        capture_image(
            request.node,
            shot_group,
            page,
            "unsaved-ordered-access-review",
            "未保存の部署リーダーと提供者の順序、候補人数、本人除外を確認",
        )
        browser.close()


@pytest.mark.parametrize(("width", "mode"), VIEWPORTS[:2] + VIEWPORTS[-2:])
def test_owner_reads_future_graph_after_closed_review(tmp_path, request, width, mode):
    """提供一覧の環境と同じ商品の仕様版・提出時の進捗を確認し、終了後は次回の経路と区別する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        items = []
        policy = "/api/publication-policy"
        with httpx.Client(base_url=url, trust_env=False) as api:
            admin, owner = headers(api, "admin"), headers(api, "provider")
            api.put(
                policy,
                headers=admin,
                json={
                    "flow": [
                        {"reviewer": "admin"},
                        {"reviewer": "person/consumer"},
                        {"reviewer": "admin", "after": [0, 1]},
                    ]
                },
            ).raise_for_status()
            for suffix, name in (("withdrawn", "取下げの次回審査"), ("rejected", "却下の次回審査")):
                item = (
                    api.post(
                        "/api/apis",
                        headers=owner,
                        json={
                            **FORM,
                            "name": name,
                            "slug": f"review-{suffix}",
                            "spec": {**SPEC, "info": {**SPEC["info"], "version": "1.7.0"}},
                        },
                    )
                    .raise_for_status()
                    .json()
                )
                path = "/api/apis/" + item["id"]
                submission = (
                    api.put(path + "/publication?published=true", headers=owner)
                    .raise_for_status()
                    .json()
                )
                items.append((suffix, name, path, submission["revision"]))
            next_flow = [
                {"reviewer": "admin"},
                {
                    "reviewer": "project_leader",
                    "after": [0],
                    "when": {"field": "environment", "value": "production"},
                },
                {"reviewer": "provider", "after": [0]},
            ]
            api.put(policy, headers=admin, json={"revision": 1, "flow": next_flow}).raise_for_status()
            for suffix, _, path, revision in items:
                if suffix == "rejected":
                    api.post(
                        path + "/publication-decisions",
                        headers=admin,
                        json={"node": 0, "approved": False, "revision": revision, "reason": "要修正"},
                    ).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        viewport = {"width": width, "height": 900}
        page = browser.new_page(viewport=viewport)
        page.set_default_timeout(30_000)
        page.goto(url)
        page.get_by_role("button", name="提供チーム", exact=True).click()
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        evidence = f"approval/{width}-{mode}"
        for suffix, name, path, revision in items:
            navigate(page, "提供するAPI")
            link = page.get_by_role("table", name="API一覧").get_by_role("link", name=name, exact=True)
            expect(link).to_have_attribute("href", "#/api/" + path.rsplit("/", 1)[1])
            if suffix == "withdrawn":
                row = link.locator("xpath=ancestor::tr")
                expect(row).to_contain_text("公開承認待ち")
                expect(row.get_by_role("cell", name="supply", exact=True)).to_be_visible()
                expect(row.get_by_role("cell", name="検証、本番", exact=True)).to_be_visible()
                capture_image(
                    request.node,
                    evidence,
                    page,
                    "publication-progress-inventory",
                    "未掲載商品の対象環境と審査状態",
                )
            link.click()
            expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()
            version = page.get_by_text("在庫 · 1.7.0 · OpenAPI 3.0.3", exact=True)
            expect(version).to_be_visible()
            if suffix == "withdrawn":
                waiting = page.get_by_text("管理者（未到達）", exact=True)
                expect(waiting).to_be_visible()
                expect(page.get_by_role("heading", name="次回の公開申請の承認経路")).to_have_count(0)
                admin_page = browser.new_page(viewport=viewport)
                try:
                    admin_page.goto(url)
                    admin_page.get_by_role("button", name="管理者", exact=True).click()
                    approve_publication(admin_page, name, "並列の管理者段階を確認")
                finally:
                    admin_page.close()
                page.reload()
                expect(version).to_be_visible()
                graph = page.locator("ol").filter(has=waiting)
                expect(graph.get_by_role("listitem")).to_have_text(
                    [
                        "管理者（承認済み）",
                        re.compile(r"^(?:person/consumer|consumer（consumer）)（承認待ち）$"),
                        "管理者（未到達）",
                    ]
                )
                capture_image(
                    request.node,
                    evidence,
                    page,
                    "publication-progress-parallel",
                    "同じ仕様版で承認済み・承認待ち・未到達を区別",
                )
                page.once("dialog", lambda dialog: dialog.accept())
                with page.expect_response(
                    lambda response: (
                        response.request.method == "PUT"
                        and response.url.startswith(url + path + "/publication")
                    )
                ) as withdrawn:
                    page.get_by_role("button", name="公開申請を取り下げる", exact=True).click()
                assert withdrawn.value.ok and withdrawn.value.json()["revision"] > revision
                expect(version).to_be_visible()
            expect(page.get_by_role("heading", name="次回の公開申請の承認経路")).to_be_visible(
                timeout=30_000
            )
            expect(page.get_by_role("heading", name="公開申請の進捗")).to_have_count(0)
            next_heading = page.get_by_role("heading", name="次回の公開申請の承認経路")
            next_graph = next_heading.locator("xpath=following-sibling::div[1]")
            next_list = next_heading.locator("xpath=following-sibling::ol[1]")
            saved = page.get_by_role("region", name="保存した下書きの公開内容")
            for route_list in (next_list, saved.get_by_role("list")):
                expect(
                    route_list.get_by_text(
                        "1 → 提供プロジェクトのリーダー（対象環境 ＝ production）", exact=True
                    )
                ).to_be_visible()
                expect(
                    route_list.get_by_text("1 → 提供プロジェクトのメンバー", exact=True)
                ).to_be_visible()
            expect(next_graph.get_by_role("img", name="承認経路図")).to_be_visible()
            capture_image(
                request.node, evidence, page, f"graph-next-{suffix}", "次回の公開申請の承認経路"
            )
        browser.close()
