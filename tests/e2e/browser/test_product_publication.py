"""商品を公開し、利用者が商品詳細から利用申請できる。"""

import json
import os
import re
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import yaml
from playwright.sync_api import Request, expect, sync_playwright

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, SPEC, headers
from tests.support.catalog_journey import (
    approve_in_browser,
    inspect_operation,
    navigate,
    open_guide_action,
    open_product_page,
)
from tests.support.guide_pages import guide_page
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_scene, capture_screen
from tests.support.video import detail as video_detail

__all__ = ["portal_session"]


def test_publish_and_apply_from_product_page(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """商品を公開し、利用者が商品詳細から利用申請できる"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        owner, user = browser.new_page(), browser.new_page(viewport={"width": 390, "height": 844})
        admin = browser.new_page()
        admin.goto(url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        navigate(admin, "届いた申請")
        admin.get_by_text("提供ガイドラインと公開承認の設定", exact=True).click()
        admin.get_by_label("提供ガイドライン", exact=True).fill("規約と接続仕様を確認")
        admin.locator("#publication-steps select").select_option("person/consumer")
        admin.get_by_role("button", name="承認段階を追加").click()
        admin.get_by_role("button", name="提供ガイドラインと承認順を保存").click()
        expect(admin.get_by_text("提供ガイドラインと公開承認の順番を保存しました")).to_be_visible()
        admin.close()
        owner.goto(url)
        owner.get_by_role("button", name="提供チーム", exact=True).click()
        open_guide_action(owner, "APIを下書き登録して公開する", "提供するAPI")
        register = owner.locator('[data-screen="inventory"]').get_by_role(
            "button", name="APIを登録", exact=True
        )
        guide_page(register, "publish-1")
        register.click()
        owner.get_by_label("API識別名（必須）", exact=True).fill("stock-and-orders")
        owner.locator("#name").fill("在庫")
        guide_page(owner.locator("#name"), "publish-2")
        owner.get_by_role("button", name="商品説明へ", exact=True).press("Enter")
        guide_page(owner.locator("#summary"), "publish-3")
        owner.get_by_text("タグを設定", exact=True).click()
        tags = owner.get_by_label("タグ", exact=True)
        tags.fill("ピッキング")
        owner.get_by_role("button", name="物流を選択").click()
        expect(tags).to_have_value("")
        tags.fill("棚卸")
        tags.press("Enter")
        owner.get_by_role("button", name="棚卸を削除").click()
        expect(owner.get_by_role("button", name="棚卸を削除")).to_have_count(0)
        tags.fill("棚卸")
        owner.get_by_role("button", name="タグを追加").click()
        generate = owner.get_by_role("button", name="入力内容からタグを自動入力")
        generate.click()
        expect(owner.get_by_role("button", name="在庫を削除")).to_have_count(1)
        expect(owner.get_by_role("button", name="棚卸を削除")).to_be_visible()
        generate.click()
        expect(owner.locator("#tag-status")).to_have_text("一致するタグはすべて入力済みです。")
        capture_image(
            request.node, "publication", owner, "tag-preview", "登録前に自動入力したタグと手入力のタグ"
        )
        owner.get_by_role("button", name="在庫を削除").click()
        expect(owner.get_by_role("button", name="在庫を削除")).to_have_count(0)
        owner.get_by_role("button", name="接続先と仕様へ", exact=True).press("Enter")
        owner.locator("#approval-summary").click()
        expect(owner.get_by_text("規約と接続仕様を確認")).to_be_visible()
        capture_screen(request.node, owner, "provider", "開始", "公開申請")
        owner.locator("#responsibility-settings > summary").click()
        owner.get_by_label("公開責任者", exact=False).fill("consumer")
        for name in ("sandbox", "staging", "production"):
            owner.locator("#" + name).select_option("sample-" + name)
        guide_page(owner.locator("#connection-summary"), "publish-4")
        prod = owner.locator(".offer-editor").last
        prod.locator("summary").first.click()
        prod.get_by_label("同意を必須にする利用規約").fill("本番情報の社外送信を禁止します")
        prod.get_by_label("承認フロー").select_option("auto")
        prod.get_by_role("button", name="申請項目を追加").click()
        prod.locator(".application-field:visible").get_by_label("申請項目名").fill("テスト実施ID")
        prod.locator(".application-field:visible").get_by_label("受理する値", exact=False).fill("QA-882")
        spec = deepcopy(SPEC)
        spec["paths"]["/orders"] = {"post": {"responses": {"201": {"description": "登録"}}}}
        owner.locator("#spec-file").set_input_files(
            {"name": "stock.json", "mimeType": "application/json", "buffer": json.dumps(spec).encode()}
        )
        expect(owner.locator("#name")).to_have_value(SPEC["info"]["title"])
        guide_page(owner.get_by_role("button", name="保存して公開申請"), "publish-5")
        capture_screen(request.node, owner, "provider", "判断前", "公開申請")
        owner.get_by_role("button", name="保存して公開申請").click()
        expect(owner.get_by_role("button", name="公開申請を取り下げる")).to_be_visible()
        capture_screen(request.node, owner, "provider", "完了", "公開申請")
        user.goto(url)
        user.get_by_role("button", name="利用チーム", exact=True).click()
        navigate(user, "届いた申請")
        capture_screen(request.node, user, "consumer", "開始", "公開審査")
        user.get_by_role("link", name="在庫", exact=True).click()
        expect(user.get_by_text("公開責任者　consumer")).to_be_visible()
        user.get_by_text("API仕様と操作一覧", exact=True).click()
        expect(user.get_by_text("POST /orders", exact=False)).to_be_visible()
        user.get_by_role("link", name="申請の詳細").click()
        expect(user.get_by_role("button", name="公開申請を承認")).to_have_count(0)
        user.get_by_role("link", name="タスク詳細へ戻る").press("Enter")
        expect(user.get_by_role("button", name="この段階を承認")).to_be_visible()
        capture_screen(request.node, user, "consumer", "判断前", "公開審査")
        user.get_by_label("判断理由").fill("提供規約を確認")
        user.once("dialog", lambda dialog: dialog.accept())
        user.get_by_role("button", name="この段階を承認").click()
        expect(user.get_by_text("公開申請の判断を記録しました")).to_be_visible()
        capture_screen(request.node, user, "consumer", "完了", "公開審査")
        owner.reload()
        expect(owner.get_by_text("公開承認待ち（2/2段階）　管理者", exact=True)).to_be_visible(
            timeout=30000
        )
        expect(owner.locator('li[aria-current="step"]')).to_have_text("管理者（承認待ち）")
        capture_image(
            request.node, "publication", owner, "review-progress", "提供者が確認する公開承認の現在地"
        )
        approve_in_browser(browser, owner, url, "在庫")
        # 再読み込み中の起動画面を、承認後の表示状態として判定しない。
        owner.get_by_role("heading", name="在庫", exact=True, level=1).wait_for()
        expect(owner.get_by_role("button", name="掲載を取り下げる")).to_be_visible()
        open_guide_action(user, "APIを探して利用を申請する", "APIカタログ")
        user.locator(".list-disclosure summary").click()
        user.get_by_label("タグ", exact=True).select_option("棚卸")
        guide_page(user.locator("#search"), "apply-1")
        user.get_by_role("button", name="検索", exact=True).click()
        expect(user.get_by_text("絞り込み中", exact=True)).to_be_visible()
        tags = user.get_by_role("row").filter(has_text="在庫").locator(".catalog-tags .tag-label")
        expect(tags).to_contain_text(["物流", "棚卸"])
        capture_image(request.node, "publication", user, "tag-filter", "棚卸タグで絞り込んだAPI一覧")
        product = user.get_by_role("link", name="在庫", exact=True)
        guide_page(product, "apply-2")
        product.click()
        orders = inspect_operation(user, "POST /orders")
        assert user.locator("button").filter(has_text="POST /orders").count() == 0
        expect(orders.get_by_role("heading", name="レスポンス")).to_be_visible()
        capture_image(request.node, "publication", user, "operations", "選んだ操作の入力と応答仕様")
        guide_page(user.get_by_role("link", name="利用申請へ進む"), "apply-3")
        capture_screen(request.node, user, "consumer", "開始", "利用申請")
        user.get_by_role("link", name="利用申請へ進む").click()
        guide_page(user.locator("#project"), "apply-4")
        user.locator("#environment").select_option("staging")
        expect(user.get_by_label("本番の利用規約に同意する")).to_be_hidden()
        user.locator("#environment").select_option("production")
        user.get_by_label("本番の利用規約に同意する").check()
        user.get_by_label("テスト実施ID（必須）").fill("QA-882")
        user.get_by_label("利用目的").fill("受注連携")
        guide_page(user.get_by_label("利用目的"), "apply-5")
        capture_screen(request.node, user, "consumer", "判断前", "利用申請")
        user.get_by_role("button", name="申請する").click()
        expect(
            user.get_by_role("row").filter(has_text="finance · 本番").get_by_text("利用中", exact=True)
        ).to_be_visible()
        expect(user.get_by_text("テスト実施ID　QA-882", exact=True)).to_be_visible()
        video_detail(
            "auto-approved",
            user.get_by_role("row").filter(has_text="finance · 本番").get_by_text("利用中", exact=True),
        )
        capture_image(request.node, "publication", user, "terms", "本番の利用条件と受理された申請内容")
        capture_screen(request.node, user, "consumer", "完了", "利用申請")
        browser.close()


def test_save_public_destination(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """本番の公開URLと検証の割り当て済み接続先を保存し、再編集時に両方を表示する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.goto(url)
        page.get_by_role("button", name="提供チーム", exact=True).click()
        navigate(page, "提供するAPI")
        page.get_by_role("button", name="APIを登録", exact=True).click()
        expect(page.locator("#spec")).to_be_hidden()
        expect(page.locator("#sandbox")).to_be_hidden()
        page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
        expect(page.locator("#spec")).to_be_visible()
        expect(page.locator("#connection-summary")).to_have_text("環境ごとの接続先　未設定")
        expect(page.locator("#sandbox")).to_be_visible()
        expect(page.locator("#approval-settings")).not_to_have_attribute("open", "")
        page.get_by_role("button", name="下書きを保存").click()
        expect(page.locator("#listing-errors")).to_be_focused()
        page.locator('#listing-errors a[href="#name"]').click()
        expect(page.locator("#name")).to_be_focused()
        expect(page.locator("#name-error")).to_have_text("API名を入力してください")
        page.locator("#name").fill("公開在庫")
        page.locator("#api-slug").fill("public-stock")
        page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
        page.locator("#sandbox").select_option("sample-sandbox")
        expect(page.locator("#connection-summary")).to_contain_text("設定済み")
        expect(page.locator("#approval-summary")).to_contain_text("設定済み")
        page.locator("#production").select_option(label="公開HTTPS URLを入力")
        base = "https://api.example.org/v1"
        entry = page.get_by_label("本番の公開ベースURL", exact=True)
        expect(entry).to_have_js_property("required", True)
        expect(page.locator("#url-sandbox")).to_have_js_property("required", False)
        entry.fill(base)
        page.get_by_role("button", name="下書きを保存").click()
        page.get_by_role("button", name="内容を編集").click()
        page.locator("#connection-summary").click()
        expect(page.get_by_label("本番の公開ベースURL", exact=True)).to_have_value(base)
        expect(page.locator("#sandbox")).to_have_value("sample-sandbox")
        expect(page.locator("#url-sandbox")).to_be_hidden()
        name = page.get_by_label("API名", exact=True)
        expect(name).to_have_value("公開在庫")
        for title in ("#name-label", "#listing-targets > legend", "#url-production-label"):
            expect(page.locator(title)).to_be_visible()
            assert (
                page.locator(title).evaluate(
                    """el => getComputedStyle(el, '::before').content.split(' / ')[0]"""
                )
                == '"*"'
            )
        capture_image(
            request.node,
            "publication",
            name.locator(".."),
            "edit-required-name",
            "保存済みのAPI名を編集する際の必須表示",
        )
        name.fill("   ")
        page.get_by_role("button", name="変更を保存").click()
        expect(name).to_have_attribute("aria-invalid", "true")
        expect(page.locator("#listing-errors")).to_be_focused()
        page.locator('#listing-errors a[href="#name"]').click()
        expect(name).to_be_focused()
        capture_image(
            request.node,
            "publication",
            page.locator("#url-field-production"),
            "public-url",
            "保存した本番の公開ベースURL",
        )
        browser.close()


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色表示で環境ごとの利用・承認条件を読み戻す"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色表示で環境ごとの利用・承認条件を読み戻す"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色表示で環境ごとの利用・承認条件を読み戻す"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色表示で環境ごとの利用・承認条件を読み戻す"),
        ),
    ],
)
def test_draft_keeps_settings_by_environment(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """商品全体の委任先と環境別の下書き設定を、未申請のまま別々の画面で読み戻す。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "提供するAPI")
    page.get_by_role("button", name="APIを登録", exact=True).click()
    page.locator("#name").fill("環境別の在庫照会API")
    page.locator("#api-slug").fill("environment-stock")
    cases = {
        "sandbox": ("sample-sandbox", "auto", "検証データだけを使う", "検証結果を保管する"),
        "production": (
            "sample-production",
            "provider",
            "本番データの用途を確認する",
            "利用目的を記録する",
        ),
    }

    def inspect_editor(*, reopened: bool) -> None:
        if reopened:
            page.locator("#connection-summary").click()
        else:
            page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
        expect(page.locator("#staging")).to_have_value("")
        for env, (binding, _, _, _) in cases.items():
            target = page.locator("#" + env)
            if not reopened:
                target.select_option(binding)
            expect(target).to_have_value(binding)
        phase = "reopened" if reopened else "before-save"
        capture(page.locator("#listing-targets"), f"environment-connections-{phase}", "環境別の接続先")
        page.locator("#approval-summary").click()
        expect(page.locator("#conditions-staging")).to_be_hidden()
        for env, (_, route, instructions, terms) in cases.items():
            section = page.locator("#conditions-" + env)
            expect(section).to_be_visible()
            section.locator(".offer-editor > summary").click()
            route_field = section.locator(f"#offer-{env}-route")
            instructions_field = section.locator(f"#offer-{env}-instructions")
            terms_field = section.locator(f"#offer-{env}-terms")
            if not reopened:
                route_field.select_option(route)
                instructions_field.fill(instructions)
                terms_field.fill(terms)
            expect(route_field, "[provider-draft-environment-route]").to_have_value(route)
            expect(instructions_field).to_have_value(instructions)
            expect(terms_field).to_have_value(terms)
            capture(section, f"environment-{env}-{phase}", f"{env}の利用・承認条件")

    inspect_editor(reopened=False)
    writes: list[str] = []

    def observe(outgoing: Request) -> None:
        target = urlsplit(outgoing.url).path
        if target.startswith("/api/apis") and outgoing.method in ("POST", "PUT", "PATCH", "DELETE"):
            writes.append(target)

    page.on("request", observe)
    with page.expect_response(
        lambda response: response.request.method == "POST" and urlsplit(response.url).path == "/api/apis"
    ) as saved:
        page.get_by_role("button", name="下書きを保存", exact=True).click()
    assert saved.value.status == 201
    product = saved.value.json()
    assert not product["published"]
    admin, provider = (headers(api, role) for role in ("admin", "provider"))
    for dept, name in (("stock-review", "在庫審査部"), ("stock-support", "在庫支援部")):
        api.put(
            "/api/workspace/units/" + dept, headers=admin, json={"kind": "department", "name": name}
        ).raise_for_status()
    policy = api.put(
        f"/api/apis/{product['id']}/policy",
        headers=provider,
        params={"revision": product["revision"]},
        json={"delegates": ["stock-review"]},
    )
    assert policy.raise_for_status().json()["delegates"] == ["stock-review"]
    expect(page.get_by_role("button", name="公開申請する", exact=True)).to_be_visible()
    page.reload()
    page.get_by_role("heading", level=1).wait_for()
    expect(page.get_by_role("button", name="公開申請する", exact=True)).to_be_visible()
    open_product_page(page, "公開範囲")
    delegates = page.get_by_role("group", name="判断を委任する部署のリーダー", exact=True)
    expect(
        delegates.get_by_role("checkbox", name="在庫審査部", exact=True),
        "[provider-draft-product-delegation]",
    ).to_be_checked()
    expect(delegates.get_by_role("checkbox", name="在庫支援部", exact=True)).not_to_be_checked()
    capture(delegates, "environment-product-delegation", "商品の委任先は環境別の承認方式と区別する")
    open_product_page(page, "API操作")
    page.get_by_role("button", name="内容を編集", exact=True).click()
    inspect_editor(reopened=True)
    expect(page.locator('[name="policy-delegates"]')).to_have_count(0)
    assert writes == ["/api/apis"]


DEFINITION_VIEWPORTS = [
    pytest.param(
        390,
        "light",
        id="narrow-light",
        marks=pytest.mark.case_detail("狭い画面の明色表示で商品定義を確認する"),
    ),
    pytest.param(
        390,
        "dark",
        id="narrow-dark",
        marks=pytest.mark.case_detail("狭い画面の暗色表示で商品定義を確認する"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("通常幅の明色表示で商品定義を確認する"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("通常幅の暗色表示で商品定義を確認する"),
    ),
]


def definition_evidence_folder(width: int, mode: str) -> str:
    """条件ごとの保存先を分け、JUnitの必須画像名は同じにそろえる。"""
    return "publication" if (width, mode) == (1440, "light") else f"publication-{width}-{mode}"


@pytest.mark.parametrize("width, mode", DEFINITION_VIEWPORTS)
def test_check_definition_before_publication(
    tmp_path: Path, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """不正な商品定義は選択直後に修正箇所を表示し、修正したYAMLと変換後のJSONで公開申請できる。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        owner = browser.new_page(viewport={"width": width, "height": 900})
        owner.goto(url)
        owner.get_by_role("button", name="提供チーム", exact=True).click()
        owner.get_by_label("表示モード").select_option(mode)
        expect(owner.locator("html")).to_have_attribute("data-mode", mode)
        navigate(owner, "提供するAPI")
        owner.get_by_role("button", name="APIを登録", exact=True).click()
        owner.locator("#name").fill("在庫")
        owner.get_by_label("API識別名（必須）", exact=True).fill("checked-definition")
        owner.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
        owner.locator("#sandbox").select_option("sample-sandbox")
        owner.locator("#spec-file").set_input_files(
            {
                "name": "incomplete.yaml",
                "mimeType": "application/yaml",
                "buffer": b"openapi: 3.1.0\ninfo: {title: Stock}\npaths: {/stock: {}}",
            }
        )
        status = owner.locator("#spec-status")
        expect(status).to_contain_text("#/info")
        expect(status).to_contain_text("version")
        capture_image(
            request.node,
            definition_evidence_folder(width, mode),
            owner.locator("#definition-editor"),
            "definition-error",
            "ファイル選択直後に表示した必須項目の不足",
        )
        owner.get_by_role("button", name="下書きを保存", exact=True).click()
        expect(owner.locator("#spec-file-error")).to_contain_text("#/info")
        expect(owner.locator("#spec-file")).to_have_attribute("aria-invalid", "true")
        owner.locator("#spec").fill(
            "openapi: 3.1.0\ninfo: {title: Stock, version: '1'}\npaths: {/stock: {}}"
        )
        owner.locator("#spec").blur()
        expect(status).to_contain_text("OpenAPI 3.1.0 の検証に成功しました")
        owner.locator("#spec-file").set_input_files(
            {"name": "stock.json", "mimeType": "application/json", "buffer": json.dumps(SPEC).encode()}
        )
        expect(status).to_contain_text("JSONをYAMLに変換しました")
        expect(owner.locator("#spec")).to_have_value(re.compile(r"openapi: 3\.0\.3"))
        owner.get_by_role("button", name="保存して公開申請").click()
        expect(owner.get_by_role("button", name="公開申請を取り下げる")).to_be_visible()
        browser.close()


@pytest.mark.parametrize(
    "width, mode",
    [
        *DEFINITION_VIEWPORTS,
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("1280pxの明色で下書き保存と再編集を確認する"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("1280pxの暗色で下書き保存と再編集を確認する"),
        ),
    ],
)
def test_definition_examples_keep_saved_yaml(
    tmp_path: Path, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """入力例の不備では更新せず、修正した定義は下書きのまま再編集できる。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        owner = browser.new_page(viewport={"width": width, "height": 900})
        owner.goto(url)
        owner.get_by_role("button", name="提供チーム", exact=True).click()
        owner.get_by_label("表示モード").select_option(mode)
        expect(owner.locator("html")).to_have_attribute("data-mode", mode)
        navigate(owner, "提供するAPI")
        owner.get_by_role("button", name="APIを登録", exact=True).click()
        owner.locator("#name").fill("入力例のある在庫")
        owner.locator("#api-slug").fill("inventory-example")
        owner.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
        owner.locator("#sandbox").select_option("sample-sandbox")
        field, status, upload = (
            owner.locator("#spec"),
            owner.locator("#spec-status"),
            owner.locator("#spec-file"),
        )
        upload.set_input_files(
            {
                "name": "inventory.json",
                "mimeType": "application/json",
                "buffer": json.dumps(SPEC).encode(),
            }
        )
        expect(status).to_contain_text("JSONをYAMLに変換しました")
        with owner.expect_response(
            lambda res: res.url == url + "/api/apis" and res.request.method == "POST"
        ) as saved_draft:
            owner.get_by_role("button", name="下書きを保存", exact=True).click()
        assert saved_draft.value.status == 201 and saved_draft.value.json()["published"] is False
        edit = owner.get_by_role("button", name="内容を編集", exact=True)
        submit = owner.get_by_role("button", name="公開申請する", exact=True)
        withdraw = owner.get_by_role("button", name="公開申請を取り下げる", exact=True)
        expect(submit).to_be_visible()
        expect(withdraw).to_have_count(0)
        saved_message = owner.get_by_text(
            "下書きを保存しました。仕様を確認して公開してください。", exact=True
        )
        expect(saved_message).to_be_visible()
        capture_scene(request.node, owner, 444, 27, "provider", saved_message)
        edit.click()
        expect(field).to_have_value(re.compile(r"^openapi: 3\.0\.3"))
        saved = field.input_value()
        assert yaml.safe_load(saved) == SPEC

        spec = deepcopy(SPEC)
        params = [
            {"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}},
            {"name": "count", "in": "query", "schema": {"type": "integer"}, "example": 2},
        ]
        body = {"schema": {"type": "object"}, "example": {"count": 2}}
        spec["paths"]["/items/{id}"] = {
            "post": {
                "parameters": params,
                "requestBody": {"content": {"application/json": body}},
                "responses": {"200": {"description": "在庫"}},
            }
        }

        def upload_json():
            upload.set_input_files(
                {
                    "name": "examples.json",
                    "mimeType": "application/json",
                    "buffer": json.dumps(spec).encode(),
                }
            )

        upload_json()
        expect(status, "[definition-example-preview-feedback]").to_contain_text(
            "入力例を example または examples に指定してください"
        )
        expect(status).to_contain_text("id")
        params[0]["example"] = 1
        params[1]["example"] = "二"
        upload_json()
        expect(status).to_contain_text("入力例がスキーマに合いません")
        expect(status).to_contain_text("count")
        params[1]["example"] = 2
        body["example"] = 2
        upload_json()
        expect(status).to_contain_text("requestBody / application/json")
        expect(status).to_contain_text("入力例がスキーマに合いません")
        save = owner.get_by_role("button", name="変更を保存", exact=True)
        save.click()
        expect(owner.locator("#spec-file-error"), "[definition-example-save-feedback]").to_contain_text(
            "requestBody / application/json"
        )
        capture_image(
            request.node,
            definition_evidence_folder(width, mode),
            owner,
            "invalid-request-example",
            "入力例の不備で変更を保存できない画面",
        )
        owner.reload()
        expect(field).to_have_value(saved, timeout=30000)

        body["example"] = {"count": 2}
        upload_json()
        expect(status).to_contain_text("JSONをYAMLに変換しました")
        save.click()
        expect(submit).to_be_visible()
        expect(withdraw).to_have_count(0)
        edit.click()
        expect(field).to_have_value(re.compile(r"^openapi: 3\.0\.3"))
        assert yaml.safe_load(field.input_value()) == spec
        capture_image(
            request.node,
            definition_evidence_folder(width, mode),
            owner,
            "saved-example-yaml",
            "保存後、YAMLで再編集できる画面",
        )
        browser.close()


@pytest.mark.parametrize("width, mode", DEFINITION_VIEWPORTS)
def test_definition_invalid_upload_and_paste(
    tmp_path: Path, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """不備のある定義の入力元を識別し、保存済み下書きを修正できる。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        owner = browser.new_page(viewport={"width": width, "height": 900})
        owner.goto(url)
        owner.get_by_role("button", name="提供チーム", exact=True).click()
        owner.get_by_label("表示モード").select_option(mode)
        expect(owner.locator("html")).to_have_attribute("data-mode", mode)
        navigate(owner, "提供するAPI")
        owner.get_by_role("button", name="APIを登録", exact=True).click()
        owner.locator("#name").fill("定義検証の在庫")
        owner.locator("#api-slug").fill("inventory-validation")
        owner.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
        owner.locator("#sandbox").select_option("sample-sandbox")
        field, status, upload = (
            owner.locator("#spec"),
            owner.locator("#spec-status"),
            owner.locator("#spec-file"),
        )
        upload.set_input_files(
            {
                "name": "inventory.json",
                "mimeType": "application/json",
                "buffer": json.dumps(SPEC).encode(),
            }
        )
        expect(status).to_contain_text("JSONをYAMLに変換しました")
        owner.get_by_role("button", name="下書きを保存", exact=True).click()
        edit = owner.get_by_role("button", name="内容を編集", exact=True)
        submit = owner.get_by_role("button", name="公開申請する", exact=True)
        withdraw = owner.get_by_role("button", name="公開申請を取り下げる", exact=True)
        expect(submit).to_be_visible()
        expect(withdraw).to_have_count(0)
        edit.click()
        expect(field).to_have_value(re.compile(r"^openapi: 3\.0\.3"))
        saved = field.input_value()
        assert yaml.safe_load(saved) == SPEC

        previews: list[str] = []

        def observe_preview(query: Request) -> None:
            if query.method == "POST" and query.url.endswith("/api/definition-preview"):
                previews.append(query.url)

        owner.on("request", observe_preview)
        upload.set_input_files(
            {"name": "oversize.yaml", "mimeType": "text/yaml", "buffer": b" " * 500_001}
        )
        expect(status).to_contain_text("500KB以内のファイルを選んでください")
        expect(upload, "[definition-invalid-upload-control]").to_have_attribute("aria-invalid", "true")
        expect(field).not_to_have_attribute("aria-invalid", "true")
        expect(field).to_have_value(saved)
        assert not previews
        owner.remove_listener("request", observe_preview)
        upload.set_input_files(
            {"name": "invalid.yaml", "mimeType": "text/yaml", "buffer": b"openapi: [\n"}
        )
        expect(status).to_contain_text("YAMLの2行1列")
        expect(upload).to_have_attribute("aria-invalid", "true")
        invalid_reference = {
            **SPEC,
            "components": {"schemas": {"Item": {"$ref": "#/components/schemas/Missing"}}},
        }
        upload.set_input_files(
            {
                "name": "missing.json",
                "mimeType": "application/json",
                "buffer": json.dumps(invalid_reference).encode(),
            }
        )
        expect(status).to_contain_text("#/components/schemas/Item/$ref")
        expect(status).to_contain_text("#/components/schemas/Missing")
        expect(upload).to_have_attribute("aria-invalid", "true")
        capture_image(
            request.node,
            definition_evidence_folder(width, mode),
            owner,
            "invalid-definition-upload",
            "定義ファイルの未解決参照をアップロード欄に示す画面",
        )
        field.fill("openapi: [\n")
        field.blur()
        expect(status).to_contain_text("YAMLの2行1列")
        expect(field).to_have_attribute("aria-invalid", "true")
        expect(upload).not_to_have_attribute("aria-invalid", "true")

        field.fill(saved)
        field.blur()
        expect(status).to_contain_text("OpenAPI 3.0.3 の検証に成功しました")
        owner.get_by_role("button", name="変更を保存", exact=True).click()
        expect(submit).to_be_visible()
        expect(withdraw).to_have_count(0)
        edit.click()
        expect(field).to_have_value(saved)
        browser.close()


def test_provider_sees_next_review_after_termination(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """提供者は提出時の承認順を追い、取り下げ・却下の後は次回の承認順を確認できる。"""
    import httpx

    from tests.support.catalog import FORM, headers

    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        provider = browser.new_page()
        reviewer = browser.new_page()
        owner, admin = (headers(api, persona) for persona in ("provider", "admin"))

        def set_order(steps: list[str]) -> None:
            endpoint = "/api/publication-policy"
            old = api.get(endpoint, headers=admin).raise_for_status().json()
            changed = api.put(endpoint, headers=admin, json={**old, "steps": steps})
            assert changed.raise_for_status().json()["steps"] == steps

        old_order = ["admin", "admin", "admin"]
        next_order = ["provider", "admin"]
        next_label = "次回の公開申請（全2段階）　提供プロジェクトのメンバー → 管理者"
        provider.goto(url)
        provider.get_by_role("button", name="提供チーム", exact=True).click()
        reviewer.goto(url)
        reviewer.get_by_role("button", name="管理者", exact=True).click()
        reason = "公開する内容を確認し直してください"
        for outcome, name in (("withdrawn", "在庫の取り下げ"), ("rejected", "在庫の却下")):
            set_order(old_order)
            product = (
                api.post("/api/apis", headers=owner, json={**FORM, "name": name, "slug": outcome})
                .raise_for_status()
                .json()
            )
            item = "/api/apis/" + product["id"]
            open_guide_action(provider, "APIを下書き登録して公開する", "提供するAPI")
            link = provider.get_by_role("link", name=name, exact=True)
            link.click()
            provider.get_by_role("button", name="公開申請する", exact=True).click()
            expect(provider.get_by_text("公開承認待ち（1/3段階）　管理者", exact=True)).to_be_visible()
            initial = api.get(item, headers=owner).raise_for_status().json()
            assert initial["publication_steps"] == old_order
            api.post(
                item + "/publication-decisions",
                headers=admin,
                json={"approved": True, "reason": "初回の確認", "revision": initial["revision"]},
            ).raise_for_status()
            set_order(next_order)

            navigate(provider, "提供するAPI")
            row = provider.get_by_role("row").filter(has=link)
            expect(row).to_contain_text("公開承認待ち（2/3段階）　管理者")
            link.click()
            expect(provider.get_by_role("heading", name="公開申請の進捗")).to_be_visible()
            expect(provider.locator(".content ol > li")).to_have_text(
                ["管理者（承認済み）", "管理者（承認待ち）", "管理者（未到達）"]
            )
            expect(provider.locator('li[aria-current="step"]')).to_have_text("管理者（承認待ち）")
            expect(provider.get_by_text(next_label, exact=True)).to_have_count(0)

            if outcome == "withdrawn":
                provider.once("dialog", lambda dialog: dialog.accept())
                with provider.expect_event("dialog"):
                    provider.get_by_role("button", name="公開申請を取り下げる", exact=True).click()
                result = "公開申請を取り下げました。"
            else:
                reviewer.goto(url + "/#/api/" + product["id"])
                reviewer.get_by_label("公開判断の理由", exact=False).fill(reason)
                reviewer.once("dialog", lambda dialog: dialog.accept(reason))
                with reviewer.expect_event("dialog"):
                    reviewer.get_by_role("button", name="公開申請を却下", exact=True).click()
                expect(reviewer.get_by_text("公開申請の判断を記録しました")).to_be_visible()
                provider.reload()
                expect(provider.get_by_role("heading", level=1, name=name, exact=True)).to_be_visible(
                    timeout=30000
                )
                result = "公開申請は却下されました。理由：" + reason

            expect(provider.get_by_text(result, exact=True).last).to_be_visible()
            expect(provider.locator('li[aria-current="step"]')).to_have_count(0)
            assert provider.get_by_text(next_label, exact=True).is_visible(), (
                f"[publication-next-{outcome}] 次回の承認順が終了後の詳細に表示されません"
            )
            closed = api.get(item, headers=owner).raise_for_status().json()
            assert closed["publication_outcome"] == outcome and not closed["published"]
            assert closed["publication_stage"] is None and closed["publication_steps"] == next_order
            if outcome == "rejected":
                assert closed["publication_reason"] == reason
            capture_image(
                request.node, "publication", provider, outcome + "-next-order", result + next_label
            )
            navigate(provider, "提供するAPI")
            expect(row).to_contain_text("未掲載")
            expect(row).not_to_contain_text("公開承認待ち")
            link.click()
            provider.get_by_role("button", name="公開申請する", exact=True).click()
            expect(
                provider.get_by_text("公開承認待ち（1/2段階）　提供プロジェクトのメンバー", exact=True)
            ).to_be_visible()
            expect(
                provider.locator(".content ol > li"), "[publication-restart-first-stage]"
            ).to_have_text(["提供プロジェクトのメンバー（承認待ち）", "管理者（未到達）"])
            restarted = api.get(item, headers=owner).raise_for_status().json()
            assert (
                restarted["publication_stage"] == "provider"
                and restarted["publication_steps"] == next_order
            )
            assert restarted["publication_outcome"] is None and not restarted["published"]
            capture_image(
                request.node,
                "publication",
                provider,
                outcome + "-restarted",
                "再申請で旧申請の承認を持ち越さず、新しい承認順の最初から開始",
            )
        browser.close()


def test_apply_environment_requirements_before_auto_approval(portal_session: PortalSession) -> None:
    """狭い申請画面で必須欄に戻って修正でき、環境別の規約と受理値を満たした申請だけを1件登録する。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": 390, "height": 844})
    form = {
        **FORM,
        "offers": {
            "sandbox": {
                "route": "auto",
                "instructions": "検証用の申請です",
                "fields": [{"label": "備考", "required": False}],
            },
            "production": {
                "route": "auto",
                "instructions": "照合済みの試験IDを入力してください",
                "terms": "本番の在庫連携にのみ使用する",
                "fields": [{"label": "試験ID", "allowed_values": ["QA-330"], "required": True}],
            },
        },
    }
    item, asset = publish(api, headers(api, "provider"), form)
    open_portal(api, page, "利用チーム")
    page.goto(str(api.base_url).rstrip("/") + "/#/api/" + asset["id"])
    page.get_by_role("link", name="利用申請へ進む", exact=True).click()
    requests: list[str] = []
    page.on(
        "request",
        lambda req: (
            requests.append(req.url)
            if req.method == "POST" and req.url.endswith(item + "/requests")
            else None
        ),
    )
    env = page.locator("#environment")
    env.select_option("sandbox")
    expect(
        page.get_by_text("検証用の申請です", exact=True), "[environment-application-instructions]"
    ).to_be_visible()
    terms = page.get_by_label("本番の利用規約に同意する")
    expect(terms).to_be_hidden()
    optional = page.get_by_label("備考（任意）", exact=True)
    expect(optional).to_be_visible()
    expect(optional).to_have_js_property("required", False)
    optional.fill("検証だけの備考")
    env.select_option("production")
    expect(optional).to_be_hidden()
    expect(
        page.get_by_text("照合済みの試験IDを入力してください", exact=True),
        "[environment-application-instructions]",
    ).to_be_visible()
    expect(page.get_by_text("本番の在庫連携にのみ使用する", exact=True)).to_be_visible()
    field = page.get_by_label("試験ID（必須）")
    expect(field).to_be_visible()
    purpose = page.locator("#reason")
    purpose.fill("在庫連携を追加する")
    submit = page.get_by_role("button", name="申請する", exact=True)
    submit.press("Enter")
    expect(page.get_by_role("alert")).to_have_text("試験IDを入力してください")
    expect(field, "[application-required-focus]").to_be_focused()
    expect(field, "[application-required-inline]").to_have_attribute("aria-invalid", "true")
    expect(field).to_have_attribute("aria-describedby", "answer-production-0-error")
    expect(page.locator("#answer-production-0-error")).to_have_text("試験IDを入力してください")
    expect(purpose).to_have_value("在庫連携を追加する")
    assert not requests
    capture(page, "missing-environment-answer", "未入力の試験IDにフォーカスし、直下に修正点を示す")

    field.fill("QA-330")
    expect(page.locator("#answer-production-0-error")).to_have_count(0)
    submit.press("Enter")
    expect(page.get_by_role("alert"), "[production-auto-terms-feedback]").to_have_text(
        "利用規約への同意が必要です"
    )
    expect(terms, "[application-terms-focus]").to_be_focused()
    expect(terms, "[application-terms-inline]").to_have_attribute("aria-invalid", "true")
    expect(terms).to_have_attribute("aria-describedby", "agree-production-error")
    expect(page.locator("#agree-production-error")).to_have_text("利用規約への同意が必要です")
    expect(field).to_have_value("QA-330")
    expect(purpose).to_have_value("在庫連携を追加する")
    assert not requests
    env.select_option("sandbox")
    expect(terms).to_be_hidden()
    expect(page.locator("#agree-production-error")).to_be_hidden()
    expect(optional).to_have_value("検証だけの備考")
    env.select_option("production")
    expect(field).to_have_value("QA-330")
    terms.check()
    expect(page.locator("#agree-production-error")).to_have_count(0)
    field.fill("QA-001")

    def submission(response):
        return response.request.method == "POST" and response.url.endswith(item + "/requests")

    with page.expect_response(submission) as denied:
        submit.click()
    assert denied.value.status == 422
    expect(page.get_by_role("alert")).to_contain_text("試験ID")
    capture(page, "invalid-environment-answer", "本番の受理条件を満たさないIDでは自動承認されない")
    field.fill("QA-330")
    with page.expect_response(submission) as saved:
        submit.evaluate("button => { button.click(); button.click(); }")
    assert saved.value.status == 201
    result = saved.value.json()
    assert result["status"] == "approved" and result["environment"] == "production"
    assert result["application"]["terms_accepted"] and result["application"]["answers"] == {
        "試験ID": "QA-330"
    }
    row = page.get_by_role("row").filter(has_text="finance · 本番")
    expect(row.get_by_text("利用中", exact=True)).to_be_visible()
    assert len(requests) == 2, "[application-single-submit] 受理されない値の1回と、連打でも成功の1回のみ"
    applications = (
        api.get(
            "/api/requests",
            headers=headers(api, "consumer"),
            params={"asset_id": asset["id"]},
        )
        .raise_for_status()
        .json()
    )
    assert [row["id"] for row in applications] == [result["id"]]
    capture(page, "valid-environment-answer", "規約同意と有効な試験IDをそろえて自動承認された申請")
