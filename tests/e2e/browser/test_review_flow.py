"""管理者と提供者が図で組み立てた経路を保存して再表示する。"""

import os

from playwright.sync_api import expect, sync_playwright

from tests.support.catalog import FORM
from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


def test_design_review_flow(tmp_path, request):
    """図で並列・合流・条件を編集し、公開ポリシーと環境別の利用条件に保存する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.goto(url)
        page.get_by_role("button", name="管理者", exact=True).click()
        navigate(page, "届いた申請")
        page.get_by_text("提供ガイドラインと公開承認の設定", exact=True).click()
        page.get_by_label("公開承認の編集方法").select_option("flow")
        page.get_by_role("button", name="選択段階と並列に追加").click()
        page.get_by_label("この段階の承認担当").select_option("member/supply")
        page.get_by_label("実行条件").select_option("environment")
        page.get_by_label("比較値", exact=False).fill("production")
        page.get_by_role("button", name="選択段階の次に追加").click()
        page.get_by_label("先行段階", exact=False).select_option(["0", "1"])
        page.get_by_text("この承認フローを試す", exact=True).click()
        page.locator("#publication-trial-applicant").select_option("provider")
        page.locator("#publication-trial-owner").select_option("supply")
        page.locator("#publication-trial-env").select_option("sandbox")
        page.get_by_role("button", name="経路と担当者を確認").click()
        expect(page.locator("#publication-trial-result")).to_contain_text("条件対象外")
        page.locator("#publication-trial-env").select_option("production")
        page.get_by_role("button", name="経路と担当者を確認").click()
        expect(page.locator("#publication-trial-result")).to_contain_text("担当者がいません")
        page.get_by_role("button", name="提供ガイドラインと承認順を保存").click()
        expect(page.get_by_text("提供ガイドラインと公開承認の順番を保存しました")).to_be_visible()
        page.reload()
        page.get_by_text("提供ガイドラインと公開承認の設定", exact=True).click()
        page.get_by_label("編集する段階").select_option("2")
        expect(page.get_by_label("先行段階", exact=False)).to_have_values(["0", "1"])
        capture_image(
            request.node,
            "approval",
            page.locator("#publication-flow"),
            "approval-graph",
            "保存した本番用の並列承認と全件合流",
        )
        owner = browser.new_page()
        response = owner.request.post(url + "/api/demo/provider").json()
        item = owner.request.post(
            url + "/api/apis", headers={"Authorization": "Bearer " + response["access_token"]}, data=FORM
        ).json()
        owner.goto(url)
        owner.get_by_role("button", name="提供チーム", exact=True).click()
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
        editor.get_by_role("button", name="選択段階と並列に追加").click()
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
