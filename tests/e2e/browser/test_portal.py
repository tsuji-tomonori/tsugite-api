"""テストごとに新しいローカルDBを用意し、提供者と利用者が画面から公開・申請・承認・実行・利用権取消を完了できることを確かめる。"""

import os
import re
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Locator, Request, Response, Route
from pytest_given import scenario

from tests.support.browser_time import expect_tokyo_time
from tests.support.catalog import invocation_headers
from tests.support.catalog_journey import catalog_journey, choose_view
from tests.support.guide_pages import guide_page
from tests.support.list_layout import visible_table_ratio
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES


@pytest.fixture
def demo_url(tmp_path: Path) -> Iterator[str]:
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "e2e.db")}
    with serve_portal(env) as url:
        yield url


@scenario("提供者の公開から承認・取消までを画面で操作する", tags=["CAT", "AUTH", "AUDIT"])
def test_user_flow(demo_url: str, request: pytest.FixtureRequest) -> None:
    """デモの提供者と利用者が公開・申請・承認・実行・権限取消を画面で完了できる"""
    catalog_journey(demo_url, request.node)


def test_home_chat_and_inquiry(demo_url: str, request: pytest.FixtureRequest) -> None:
    """ログイン直後のチャットで商品と手順を調べ、運営への問い合わせを明示的に送信できる。"""
    import httpx
    from playwright.sync_api import expect, sync_playwright

    from packages.frontend.src.web_app.content.guide_content import BY_ID
    from packages.tools.demo.seed_marketplace import CATALOG, offer, seed

    with httpx.Client(base_url=demo_url + "/api/", trust_env=False) as api:
        public_stock = seed(api, 1)[0]
        token = api.post("demo/provider").raise_for_status().json()["access_token"]
        draft = (
            api.post(
                "apis",
                headers={"Authorization": "Bearer " + token},
                json={**offer(CATALOG[0]), "name": "在庫照会の未公開原稿", "slug": "unpublished-stock"},
            )
            .raise_for_status()
            .json()["id"]
        )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(demo_url)
        page.get_by_role("button", name="利用チーム", exact=True).click()
        expect(page.get_by_role("heading", level=1, name="ホーム", exact=True)).to_be_visible()
        expect(page.get_by_role("link", name="公開審査", exact=True)).to_have_count(0)
        page.get_by_role("link", name="チャットで質問する").press("Enter")
        expect(page.get_by_role("heading", level=1, name="チャット", exact=True)).to_be_visible()
        question_box = page.get_by_label("質問", exact=True)
        expect(question_box).to_be_visible()
        for width in (1280, 390):
            page.set_viewport_size({"width": width, "height": 844})
            page.wait_for_function(
                """width => {
                const heading = document.querySelector(".content h1").getBoundingClientRect();
                const index = document.querySelector(".chat-index").getBoundingClientRect();
                const panel = document.querySelector(".chat-conversation").getBoundingClientRect();
                const field = document.getElementById("chat-question").getBoundingClientRect();
                const label = document.querySelector(".chat-composer .field > span");
                return innerWidth === width && field.left > panel.left && field.right < panel.right &&
                    Math.abs(label.getBoundingClientRect().left - field.left) <= 1 &&
                    (width === 1280
                        ? index.width > 0 && Math.abs(heading.left - index.left) <= 1 &&
                          index.right < panel.left && Math.abs(index.top - panel.top) <= 1
                        : !index.width && Math.abs(heading.left - panel.left) <= 1);
            }""",
                arg=width,
            )
        question_box.fill("　 ")
        question_box.press("Enter")
        expect(question_box).to_be_focused()
        assert not question_box.evaluate("el => el.checkValidity()")
        expect(page.get_by_role("log", name="会話")).to_be_empty()
        question_box.fill("")
        expect(page.get_by_role("heading", name="質問の例")).to_be_visible()
        # 初回の受付応答を保留し、処理速度に依存せず待機中の表示を確認する。
        held: list[Route] = []
        page.route("**/api/chat", lambda route: held.append(route), times=1)
        catalog_question = "在庫を確認できるAPIを探して"
        page.get_by_role("button", name=catalog_question, exact=True).press("Enter")
        history = page.get_by_role("log", name="会話")
        pending = history.get_by_role("status")
        expect(pending).to_have_text("回答を準備しています…")
        animation = "el => getComputedStyle(el, '::before').animationName"
        assert pending.evaluate(animation) == "chat-spin"
        capture_image(request.node, "chat", page, "pending", "回答を準備している間に表示するリング")
        page.emulate_media(reduced_motion="reduce")
        assert pending.evaluate(animation) == "none"
        expect(pending).to_be_visible()
        held[0].continue_()
        catalog_turn = history.locator("article.chat-turn").filter(has_text=catalog_question)
        products = catalog_turn.locator('a[href^="#/api/"]')
        expect(products.first).to_be_visible()
        assert 0 < products.count() <= 3, "[chat-at-most-three-candidates]"
        expect(catalog_turn.locator(f'a[href="#/api/{public_stock}"]')).to_be_visible()
        expect(catalog_turn.locator(f'a[href="#/api/{draft}"]')).to_have_count(0)
        expect(pending).to_have_count(0)
        capture_image(request.node, "chat", page, "recommendation", "日本語の質問への商品候補")
        guide_question = "APIキーを発行する手順を教えて"
        page.get_by_label("質問", exact=True).fill(guide_question)
        page.get_by_role("button", name="質問を送信", exact=True).click()
        manual = history.locator("article.chat-turn").filter(has_text=guide_question)
        source = manual.locator("details.chat-source").filter(has_text=BY_ID["credential"].title)
        expect(source.locator("ol > li"), "[chat-citation-real-steps]").to_have_text(
            list(BY_ID["credential"].steps)
        )
        reference = source.get_by_role("link", name="ガイドで確認", exact=True)
        expect(reference, "[chat-citation-opens-guide]").to_have_attribute("href", "#/guide/credential")
        expect(history.get_by_role("button", name="この質問を運営に送信")).to_have_count(0)
        capture_image(
            request.node,
            "chat",
            page,
            "credential-reference",
            "チャットに表示した利用者向けの手順と参照先",
        )
        reference.click()
        expect(page.get_by_role("heading", name=BY_ID["credential"].title, exact=True)).to_be_visible()
        page.go_back()
        expect(page.get_by_role("heading", level=1, name="チャット", exact=True)).to_be_visible()
        question = "月面探査車の走行距離を取得できるAPIを探して"
        sent = []
        page.on(
            "request",
            lambda req: (
                sent.append(req.post_data_json)
                if req.method == "POST" and req.url.endswith("/api/inquiries")
                else None
            ),
        )
        page.get_by_label("質問", exact=True).fill(question)
        page.get_by_role("button", name="質問を送信", exact=True).click()
        turn = history.locator("article.chat-turn").filter(has_text=question)
        send = turn.get_by_role("button", name="この質問を運営に送信")
        expect(send).to_be_visible()
        expect(turn.locator(".chat-source"), "[chat-unrelated-result-is-empty]").to_have_count(0)
        request.node.user_properties.append(
            (
                "finding",
                "商品候補に未公開の原稿を含めず最大3件。操作の質問は利用者向けの発行手順を示す。"
                "登録情報にない走行距離の質問の候補・参照先は0件。",
            )
        )
        assert not sent
        capture_image(
            request.node, "chat", page, "unmatched", "質問に合う商品がなく運営へ送信できる状態"
        )
        send.press("Enter")
        expect(turn.get_by_role("status")).to_contain_text("問い合わせを受け付けました。受付番号")
        expect(send).to_have_count(0)
        assert [item["question"] for item in sent] == [question]
        page.get_by_role("link", name="自分の問い合わせ", exact=True).click()
        expect(page.get_by_role("row").filter(has_text=question)).to_contain_text("回答待ち")
        capture_image(request.node, "chat", page, "inquiry", "受付後に確認した自分の問い合わせ")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()


def test_header_search_suggestions(demo_url: str, request: pytest.FixtureRequest) -> None:
    """入力中の画面・API・手順の候補を開き、候補を選ばず検索しても関連記事を読める。"""
    import httpx
    from playwright.sync_api import expect, sync_playwright

    from packages.tools.demo.seed_marketplace import seed

    with httpx.Client(base_url=demo_url + "/api/", trust_env=False) as api:
        seed(api, 1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.goto(demo_url)
        page.get_by_role("button", name="利用チーム", exact=True).click()
        field = page.get_by_label("画面・API・マニュアルを検索")
        panel = page.locator("#global-suggestions")
        field.fill("アクセスログ")
        shortcut = panel.get_by_role("link", name="画面 アクセスログ")
        expect(shortcut).to_be_visible()
        field.press("ArrowDown")
        expect(shortcut).to_be_focused()
        capture_image(
            request.node, "header-search", page, "screen-shortcut", "画面名でアクセスログを選択"
        )
        shortcut.press("Enter")
        expect(page).to_have_url(demo_url.rstrip("/") + "/#/logs")
        expect(panel).to_be_hidden()
        field.fill("両替")
        asset = panel.locator('a[href^="#/api/"]').first
        expect(asset).to_contain_text("為替")
        field.press("ArrowDown")
        expect(asset).to_be_focused()
        asset.press("Enter")
        expect(page.locator(".crumb")).to_contain_text("API")
        expect(panel).to_be_hidden()
        field.fill("確認")
        expect(panel.locator('a[href^="#/api/"]').first).to_be_visible()
        expect(panel.locator('a[href^="#/guide/"]').first).to_be_visible()
        capture_image(
            request.node, "header-search", page, "suggestions", "ヘッダーに表示したAPIとマニュアルの候補"
        )
        field.fill("夜間バッチ")
        article = panel.locator('a[href="#/guide/credential"]')
        expect(article).to_be_visible()
        article.click()
        expect(page.locator(".guide-article")).to_be_visible()
        field.fill("夜間バッチ")
        field.press("Enter")
        expect(page.locator(".content a[href='#/guide/credential']")).to_be_visible()
        field.fill("unmatchedXYZ")
        expect(panel).to_have_text("候補が見つかりませんでした。")
        field.press("Escape")
        expect(panel).to_be_hidden()
        browser.close()


def test_submit_from_inquiries(demo_url: str, request: pytest.FixtureRequest) -> None:
    """利用者が問い合わせ画面から送信すると受付番号が表示され、再訪しても回答待ちの履歴を確認できる。"""
    from playwright.sync_api import expect, sync_playwright

    from tests.support.catalog_journey import navigate

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(demo_url)
        page.get_by_role("button", name="利用チーム", exact=True).click()
        navigate(page, "問い合わせ")
        question = "新しいプロジェクトの利用手順を教えてください"
        page.get_by_role("link", name="新しい問い合わせ", exact=True).click()
        field = page.get_by_label("問い合わせ内容")
        field.fill("中止する問い合わせ")
        page.get_by_role("link", name="キャンセル").click()
        expect(page.get_by_text("中止する問い合わせ")).to_have_count(0)
        page.get_by_role("link", name="新しい問い合わせ", exact=True).click()
        expect(field).to_have_value("")
        field.fill(question)
        page.get_by_role("button", name="問い合わせを送信").click()
        receipt = page.get_by_role("status").filter(has_text="問い合わせを受け付けました。受付番号 ")
        expect(receipt).to_be_visible()
        key = receipt.inner_text().split("受付番号 ")[1]
        ticket = page.get_by_role("row").filter(has_text=question)
        expect(ticket.get_by_role("rowheader", name=key, exact=True)).to_be_visible()
        expect(ticket.get_by_text("回答待ち")).to_be_visible()
        expect(page.locator("#inquiry-question")).to_have_count(0)
        capture_image(
            request.node, "inquiries", page, "submitted", "問い合わせ画面の受付番号と回答待ちの履歴"
        )
        page.reload()
        expect(ticket.get_by_role("rowheader", name=key, exact=True)).to_be_visible()
        expect(ticket).to_have_count(1)
        admin = browser.new_page()
        admin.goto(demo_url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        navigate(admin, "問い合わせ")
        choose_view(admin, "inquiry-scope", "incoming")
        incoming = admin.get_by_role("row").filter(has_text=key)
        incoming.get_by_text("回答する", exact=True).click()
        answer = "プロジェクトの詳細画面から利用を申請してください。"
        incoming.get_by_label("回答", exact=True).fill(answer)
        incoming.get_by_role("button", name="回答を送信").click()
        expect(incoming.get_by_text(answer, exact=True)).to_be_visible()
        page.reload()
        expect(ticket.get_by_text(answer, exact=True)).to_be_visible()
        capture_image(
            request.node, "inquiries", page, "answered", "受付番号と運営の回答を確認した申請者の履歴"
        )
        browser.close()


def test_large_catalog(demo_url: str, request: pytest.FixtureRequest) -> None:
    """24業務・20拠点の公開480件を全件照合し、PC・スマートフォンの検索とページ送りを確認する"""
    import httpx
    from playwright.sync_api import expect, sync_playwright

    from packages.tools.demo.seed_marketplace import CATALOG, offer, seed
    from tests.support.catalog_journey import browser_evidence, navigate

    with httpx.Client(base_url=demo_url + "/api/", trust_env=False) as api:
        ids = seed(api, 20)
        provider = {"Authorization": "Bearer " + api.post("demo/provider").json()["access_token"]}
        consumer = {"Authorization": "Bearer " + api.post("demo/consumer").json()["access_token"]}
        draft = api.post("apis", headers=provider, json=offer(CATALOG[0], 21)).raise_for_status().json()
        observed: list[str] = []
        for page in range(1, 41):
            result = (
                api.get("catalog-page", params={"page": page}, headers=consumer)
                .raise_for_status()
                .json()
            )
            assert (result["total"], result["page"], len(result["items"])) == (480, page, 12)
            observed.extend(item["id"] for item in result["items"])
        assert len(set(observed)) == 480 and set(observed) == set(ids)
        assert draft["id"] not in observed
        assert (
            api.get("catalog-page", headers=provider, params={"inventory": True}).json()["total"] == 481
        )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        desktop = browser.new_page(viewport={"width": 1440, "height": 960})
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        with browser_evidence(request.node, "marketplace", desktop, mobile) as capture:
            for view in (desktop, mobile):
                view.goto(demo_url)
                view.get_by_role("button", name="利用チーム", exact=True).click()
                navigate(view, "APIカタログ")
                expect(view.get_by_role("heading", name="API一覧（480件）")).to_be_visible()
                expect(view.locator(".result-table tbody tr")).to_have_count(12)
                assert visible_table_ratio(view.get_by_role("table", name="API一覧")) >= 0.70
                expect(view.get_by_label("キーワードで検索")).to_be_visible()
                assert view.evaluate("document.documentElement.scrollWidth <= innerWidth")
            desktop.locator("summary").filter(has_text="詳細な検索条件").click()
            desktop.get_by_label("表示件数").select_option("24")
            expect(desktop.locator(".result-table tbody tr")).to_have_count(24)
            expect(desktop).to_have_url(re.compile("size=24"))
            desktop.locator("summary").filter(has_text="詳細な検索条件").click()
            desktop.get_by_label("表示件数").select_option("12")
            expect(desktop.locator(".result-table tbody tr")).to_have_count(12)
            capture(desktop, "catalog", "480件の公開カタログ。先頭12件を表示するデスクトップ画面")
            first = mobile.locator(".result-table tbody tr").first
            region = mobile.get_by_role("region", name="API一覧", exact=True)
            name = first.get_by_role("rowheader")
            pinned = name.evaluate("el => el.getBoundingClientRect().left")
            assert region.evaluate("el => el.scrollWidth > el.clientWidth")
            capture(mobile, "phone", "390px幅で同じ公開カタログを表示")
            for title in ("タグ", "提供元", "環境", "更新日"):
                cell = first.locator(f'[data-label="{title}"]')
                cell.evaluate("el => el.scrollIntoView({block: 'nearest', inline: 'start'})")
                expect(cell).to_be_in_viewport()
                bounds = cell.bounding_box()
                assert bounds and 0 <= bounds["x"] < bounds["x"] + bounds["width"] <= 390
                assert abs(name.evaluate("el => el.getBoundingClientRect().left") - pinned) <= 1
                assert name.evaluate("el => el.getBoundingClientRect().right") <= bounds["x"] + 1
            assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth && scrollX === 0")
            toggle = mobile.get_by_role("button", name="ナビゲーション", exact=True)
            toggle.click()
            rail = mobile.get_by_role("navigation", name="ポータル", exact=True)
            discover = rail.get_by_role("link", name="APIを探す", exact=True)
            catalog = rail.get_by_role("link", name="APIカタログ", exact=True)
            # 現在地の分類は最初から開いているため、一度閉じて展開し直す。
            expect(catalog).to_be_visible()
            discover.press("Enter")
            expect(catalog).to_have_count(0)
            discover.press("Enter")
            expect(catalog).to_be_visible()
            capture(mobile, "expanded-rail", "390px幅で「APIを探す」の直下から移動先を選べる")
            discover.press("Enter")
            expect(catalog).to_have_count(0)
            discover.press("Enter")
            catalog.click()
            expect(toggle).to_have_attribute("aria-expanded", "false")
            desktop.get_by_role("button", name="次へ").click()
            expect(desktop.get_by_text("13–24 件を表示")).to_be_visible()
            assert "page=2" in desktop.url
            pager = desktop.get_by_role("navigation", name="API一覧のページ")
            expect(pager.get_by_role("button", name="20", exact=True)).to_be_visible()
            pager.get_by_role("button", name="40", exact=True).click()
            expect(pager.locator('[aria-current="page"]')).to_have_text("40")
            expect(desktop.get_by_text("40 / 40 ページ")).to_be_visible()
            desktop.go_back()
            expect(desktop.get_by_text("13–24 件を表示")).to_be_visible()
            desktop.get_by_role("button", name="前へ").click()
            expect(desktop.get_by_text("1–12 件を表示")).to_be_visible()
            mobile.locator("summary").filter(has_text="検索条件").click()
            mobile.get_by_label("キーワードで検索").fill("岐阜")
            mobile.get_by_label("提供環境").select_option("production")
            mobile.get_by_label("提供環境").press("Tab")
            expect(mobile.get_by_label("タグ", exact=True)).to_be_focused()
            mobile.get_by_label("キーワードで検索").press("Enter")
            expect(mobile.get_by_role("heading", name="API一覧（6件）")).to_be_visible()
            expect(mobile.locator(".result-table tbody tr")).to_have_count(6)
            assert all("岐阜" in name for name in mobile.locator(".asset-title").all_text_contents())
            shared = mobile.url
            assert "environment=production" in shared and "q=" in shared
            mobile.locator(".asset-title").first.click()
            back = mobile.get_by_role("link", name="APIカタログへ戻る")
            expect(back).to_have_attribute("href", shared[shared.index("#") :])
            back.click()
            expect(mobile).to_have_url(shared)
            filtered_heading = mobile.get_by_role("heading", name="API一覧（6件）", exact=True)
            rows = mobile.locator(".result-table tbody tr")
            keyword = mobile.get_by_label("キーワードで検索")
            # URLが変わっただけでは、検索結果の読み直しは終わっていない。
            expect(
                filtered_heading, "[catalog-return-before-reload] 戻った検索結果を確認"
            ).to_be_visible()
            expect(keyword).to_have_value("岐阜")
            expect(rows).to_have_count(6)
            expect(mobile.locator("#app")).not_to_have_attribute("aria-busy", "true")

            def restored_catalog(response: Response) -> bool:
                endpoint = urlsplit(response.url)
                params = parse_qs(endpoint.query)
                return (
                    response.request.method == "GET"
                    and endpoint.path == "/api/catalog-page"
                    and params.get("inventory") == ["false"]
                    and params.get("page") == ["1"]
                    and params.get("q") == ["岐阜"]
                    and params.get("environment") == ["production"]
                )

            # 再起動は既存の30秒境界、取得後の業務表示は従来の5秒で確認する。
            with mobile.expect_response(restored_catalog, timeout=30_000) as refreshed:
                mobile.reload(timeout=30_000)
            assert refreshed.value.ok, "[catalog-reload-response] 同じ条件の再取得に失敗"
            payload = refreshed.value.json()
            assert (payload["total"], payload["page"], len(payload["items"])) == (
                6,
                1,
                6,
            )
            expect(filtered_heading, "[catalog-reload-render] 再取得した6件を表示").to_be_visible()
            expect(mobile).to_have_url(shared)
            expect(keyword).to_have_value("岐阜")
            expect(rows).to_have_count(6)
            capture(mobile, "filtered", "キーワードと本番環境で絞り、480件から目的の6件を抽出")
            mobile.locator("summary").filter(has_text="検索条件").click()
            mobile.get_by_label("キーワードで検索").fill("該当なしの検索語")
            mobile.get_by_label("キーワードで検索").press("Enter")
            expect(mobile.get_by_text("該当するAPIはありません。")).to_be_visible()
            expect(mobile.locator(".result-table tbody tr")).to_have_count(0)
            capture(mobile, "empty", "該当なしを明示し、検索条件を変更できる画面")
            desktop.goto(demo_url + "/#/api/" + ids[0])
            detail = desktop.locator(".doc-operation").filter(has_text="GET /items/{sku}")
            detail.locator("summary").first.click()
            schema = detail.get_by_text("application/json のスキーマ", exact=True).first
            schema.click()
            fields = schema.locator("..").locator("pre")
            expect(fields).to_contain_text('"stock"')
            fields.scroll_into_view_if_needed()
            capture(desktop, "stock-schema", "倉庫在庫の詳細操作で返るSKUと在庫数の仕様")
        browser.close()
    request.node.user_properties.append(
        (
            "finding",
            "実測値：24業務×20拠点の公開480件、未公開1件。全40ページを照合し、重複・欠落・下書き混入は各0件。390pxと1440pxで横幅内に収まり、検索ボタンをキーボードで実行できた。",
        )
    )


def test_console_visual_modes(demo_url: str, request: pytest.FixtureRequest) -> None:
    """両テーマで表示・操作の役割と現行の継手マークを保ち、文字のコントラストと入力保持を確認する。"""
    import httpx
    from playwright.sync_api import expect, sync_playwright

    from packages.tools.demo.seed_marketplace import seed
    from tests.support.catalog_journey import browser_evidence, navigate

    with httpx.Client(base_url=demo_url + "/api/", trust_env=False) as api:
        seed(api, 1)

    def contrast(locator: Locator) -> float:
        ratio: float = locator.evaluate("""element => {
            const style = getComputedStyle(element);
            let parent = element;
            while (getComputedStyle(parent).backgroundColor === 'rgba(0, 0, 0, 0)') {
                parent = parent.parentElement;
            }
            const luminance = color => color.match(/\\d+/g).slice(0,3)
                .map(n => Number(n)/255).map(n => n <= .04045 ? n/12.92 : ((n+.055)/1.055)**2.4)
                .reduce((sum, n, i) => sum+n*[.2126,.7152,.0722][i], 0);
            const a = luminance(style.color), b = luminance(getComputedStyle(parent).backgroundColor);
            return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
        }""")
        return ratio

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, color_scheme="light")
        with browser_evidence(request.node, "visual-modes", page, page) as capture:
            page.goto(demo_url)
            page.get_by_role("button", name="提供チーム", exact=True).click()
            navigate(page, "APIカタログ")
            catalog_group = page.get_by_role("navigation", name="ポータル", exact=True).get_by_role(
                "link", name="APIを探す", exact=True
            )
            if catalog_group.get_attribute("aria-expanded") == "false":
                catalog_group.click()
            expect(page.locator('.rail-links a[aria-current="page"]')).to_have_text("APIカタログ")
            link = page.locator(".asset-title").first
            expect(link).to_be_visible()
            page.locator("summary").filter(has_text="検索条件").click()
            search = page.get_by_role("button", name="検索", exact=True)
            logout = page.get_by_role("button", name="ログアウト", exact=True)
            mode = page.get_by_label("表示モード")
            palettes = (
                (
                    "light",
                    "rgb(27, 39, 65)",
                    "rgb(70, 85, 207)",
                    "rgb(255, 255, 255)",
                    "rgb(247, 249, 252)",
                    ("rgb(37, 36, 32)", "rgb(88, 87, 83)"),
                ),
                (
                    "dark",
                    "rgb(237, 241, 250)",
                    "rgb(131, 155, 255)",
                    "rgb(27, 36, 53)",
                    "rgb(23, 31, 45)",
                    ("rgb(239, 238, 235)", "rgb(192, 189, 182)"),
                ),
            )
            for theme, ink, primary, surface, background, mark_colors in palettes:
                mode.select_option(theme)
                expect(link).to_have_css("color", ink)
                # 検索条件を開いたポインターが、後から重なるログアウトの色を変えないようにする。
                page.mouse.move(0, 0)
                page.get_by_label("個人メニュー").press("Enter")
                expect(logout).to_have_css("background-color", primary)
                logout_ratio = contrast(logout)
                expect(page.locator(".mast")).to_have_css("background-color", surface)
                expect(search).to_have_css("background-color", primary)
                expect(page.locator("body")).to_have_css("background-color", background)
                expect(search).to_have_css("border-radius", "8px")
                expect(page.locator(".result-table").first).to_have_css("border-radius", "12px")
                expect(page.locator(".form-select").first).to_have_css("border-radius", "8px")
                mark = page.locator(".mast .brand-mark")
                expect(mark).to_be_visible()
                logo = mark.evaluate("""element => {
                    const style = getComputedStyle(element);
                    const matrix = new DOMMatrixReadOnly(style.transform);
                    return {
                        angle: Math.round(Math.atan2(matrix.b, matrix.a) * 180 / Math.PI),
                        background: style.backgroundColor,
                        rings: ['::before', '::after'].map(pseudo => {
                            const ring = getComputedStyle(element, pseudo);
                            return [ring.content, ring.borderTopWidth, ring.borderTopStyle,
                                ring.borderTopLeftRadius, ring.borderTopColor];
                        }),
                    };
                }""")
                assert logo == {
                    "angle": -35,
                    "background": "rgba(0, 0, 0, 0)",
                    "rings": [['""', "2px", "solid", "6px", color] for color in mark_colors],
                }, "[brand-ring-angle] 現行マークの二輪の形と傾きを保つ"
                logout.press("Escape")
                selected_child = page.locator('.rail-links a[aria-current="page"]')
                expect(selected_child).to_be_visible()
                selected_child.hover()
                hovered_child_ratio = contrast(selected_child)
                assert hovered_child_ratio >= 4.5
                page.mouse.move(0, 0)
                readings = [
                    (label, contrast(item))
                    for label, item in (
                        ("本文", page.locator(".description").first),
                        ("リンク", link),
                        ("検索", search),
                        ("入力", page.locator("#filter-env")),
                        ("現在地", page.locator(".nav-item.active")),
                    )
                ]
                readings.append(("ログアウト", logout_ratio))
                assert all(ratio >= 4.5 for _, ratio in readings)
                readings.append(("現在地のリンク（ホバー）", hovered_child_ratio))
                request.node.user_properties.append(
                    (
                        "finding",
                        theme
                        + " の文字コントラスト比　"
                        + "、".join(f"{k} {v:.2f}:1" for k, v in readings),
                    )
                )
                capture(
                    page,
                    theme,
                    "継手APIの"
                    + ("ライト" if theme == "light" else "ダーク")
                    + "配色で12種類のAPIを表示",
                )
            page.reload()
            page.get_by_role("heading", level=1).wait_for()
            expect(mode).to_have_value("dark")
            navigate(page, "提供するAPI")
            registration = page.get_by_role("button", name="APIを登録")
            expect(registration).to_have_css("background-color", "rgb(27, 36, 53)")
            registration.click()
            page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
            for name in ("下書きを保存", "保存して公開申請"):
                expect(page.get_by_role("button", name=name, exact=True)).to_have_css(
                    "background-color", "rgb(131, 155, 255)"
                )
            page.get_by_role("button", name="基本情報", exact=True).press("Enter")
            page.get_by_label("API名", exact=True).fill("入力中のAPI")
            mode.select_option("light")
            expect(page.get_by_label("API名", exact=True)).to_have_value("入力中のAPI")
            page.get_by_label("画面・API・マニュアルを検索").fill("配送")
            page.once("dialog", lambda dialog: dialog.dismiss())
            with page.expect_event("dialog"):
                page.get_by_label("画面・API・マニュアルを検索").press("Enter")
            expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
            expect(page.get_by_label("API名", exact=True)).to_have_value("入力中のAPI")
            page.once("dialog", lambda dialog: dialog.accept())
            with page.expect_event("dialog"):
                page.get_by_label("画面・API・マニュアルを検索").press("Enter")
            expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
            expect(page.locator(".result-table tbody tr")).to_have_count(1)
            expect(link).to_contain_text("配送")
            mode.select_option("auto")
            page.emulate_media(color_scheme="dark")
            expect(link).to_have_css("color", "rgb(237, 241, 250)")
            page.set_viewport_size({"width": 390, "height": 844})
            page.reload()
            page.get_by_role("heading", level=1).wait_for()
            navigate(page, "業務操作履歴")
            expect(page.locator(".result-table tbody tr").first).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            capture(page, "mobile-dark", "端末のダーク設定を引き継いだ390px幅の業務操作履歴")
            page.emulate_media(forced_colors="active")
            assert page.evaluate("matchMedia('(forced-colors: active)').matches")
            page.locator("summary").filter(has_text="検索条件").click()
            page.get_by_label("操作", exact=True).press("Tab")
            button = page.get_by_role("button", name="絞り込む")
            expect(button).to_be_focused()
            expect(button).to_have_css("outline-style", "solid")
            capture(page, "forced", "OSの強制カラーで表示した業務操作履歴とキーボードのフォーカス枠")
        browser.close()


def test_governance_console(demo_url: str, request: pytest.FixtureRequest) -> None:
    """3役で利用状況、ユーザー管理、名称で選んだ宛先への通知、ログ保存、掲載終了を確認する。"""
    import json
    import re

    import httpx
    from playwright.sync_api import expect, sync_playwright

    from tests.support.catalog import approved, headers
    from tests.support.catalog_journey import browser_evidence, navigate

    with httpx.Client(base_url=demo_url, trust_env=False) as api, sync_playwright() as pw:
        operator, owner, consumer = (headers(api, r) for r in ("admin", "provider", "consumer"))
        key, _, path = approved(api, owner, consumer)
        api.put(
            "/api/workspace/units/sales", headers=operator, json={"name": "営業部", "kind": "department"}
        ).raise_for_status()
        api.put(
            "/api/workspace/units/finance",
            headers=operator,
            json={"name": "受注から出荷までの納期改善", "kind": "project", "parent": "sales"},
        ).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        admin, provider, user = (
            browser.new_page(viewport={"width": 1440, "height": 960}, timezone_id="Asia/Tokyo")
            for _ in range(3)
        )
        for view in (admin, provider):
            view.on("dialog", lambda dialog: dialog.accept())
        with browser_evidence(request.node, "governance", provider, user) as capture:
            for view, label, role in (
                (admin, "管理者", "管理者"),
                (provider, "提供チーム", "利用者"),
                (user, "利用チーム", "利用者"),
            ):
                view.goto(demo_url)
                view.get_by_role("button", name=label, exact=True).click()
                expect(view.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
                navigate(view, "利用状況")
                expect(view.get_by_text(role + "としての利用状況")).to_be_visible()

            navigate(admin, "ユーザー管理")
            invite = admin.get_by_role("link", name="ユーザーを追加", exact=True)
            expect(admin.get_by_label("氏名（必須）")).to_have_count(0)
            invite.click()
            admin.get_by_role("link", name="キャンセル").click()
            expect(invite).to_be_visible()
            invite.click()
            admin.get_by_label("氏名（必須）").fill("一覧 花子")
            admin.get_by_label("ユーザー名（メールアドレス）").fill("catalog-reader@example.org")
            guide_page(admin.get_by_label("氏名（必須）"), "member-1")
            admin.get_by_label("所属プロジェクト").select_option("finance")
            guide_page(admin.get_by_role("button", name="追加する"), "member-2")
            admin.get_by_role("button", name="追加する").click()
            row = admin.get_by_role("row").filter(has_text="catalog-reader@example.org")
            expect(row).to_be_visible()
            guide_page(row, "member-3")
            capture(admin, "members", "管理者が追加した利用者と所属プロジェクト")
            row.get_by_role("link", name="権限・アカウントの詳細").click()
            admin.get_by_role("button", name="削除", exact=True).click()
            admin.get_by_role("dialog", name="利用者の削除を確認").get_by_role(
                "button", name="削除する", exact=True
            ).click()
            expect(admin.get_by_role("heading", name="ユーザー管理", exact=True)).to_be_visible()
            expect(row).to_have_count(0)
            capture(admin, "member-removed", "catalog-reader@example.org の削除後のユーザー一覧")
            recipient = "営業部 / 受注から出荷までの納期改善"
            for view, label, field, option, expected in (
                (admin, "管理者からのお知らせ", "送信先", recipient, "finance"),
                (
                    provider,
                    "在庫API更新予定",
                    "送信先のAPIと利用プロジェクト",
                    f"在庫 · {recipient} · 検証",
                    f"{key}/finance/sandbox",
                ),
            ):
                view.locator(".bell-button").click()
                if view == admin:
                    guide_page(view.get_by_text("利用者に通知を送る"), "notice-1")
                compose = view.get_by_role("link", name="利用者に通知を送る")
                expect(view.get_by_label("お知らせ本文")).to_have_count(0)
                compose.click()
                view.get_by_role("link", name="キャンセル").click()
                expect(view.get_by_role("link", name="受信した通知", exact=True)).to_have_attribute(
                    "aria-current", "page"
                )
                expect(view.get_by_label("お知らせ本文")).to_have_count(0)
                compose.click()
                assert view.get_by_label(field, exact=True).select_option(label=option) == [expected]
                view.get_by_label("件名").fill(label)
                view.get_by_label("お知らせ本文").fill("検証環境の利用時間を変更します。")
                if view == admin:
                    guide_page(view.get_by_label("お知らせ本文"), "notice-2")
                view.get_by_role("button", name="通知を送信", exact=True).click()
                expect(view.get_by_text("通知を送信しました")).to_be_visible()
            navigate(provider, "アラート")
            create_rule = provider.get_by_role("link", name="利用件数のアラートを設定", exact=True)
            expect(provider.get_by_label("しきい値（件）")).to_have_count(0)
            create_rule.click()
            provider.get_by_role("link", name="キャンセル").click()
            create_rule.click()
            provider.get_by_label("しきい値（件）").fill("2")
            provider.get_by_label("集計期間").select_option("1440")
            guide_page(provider.get_by_label("しきい値（件）"), "alerts-1")
            provider.get_by_label("到達時の動作").select_option("stop")
            guide_page(provider.get_by_label("到達時の動作"), "alerts-2")
            guide_page(provider.get_by_role("button", name="ルールを保存"), "alerts-3")
            provider.get_by_role("button", name="ルールを保存").click()
            expect(provider.get_by_text("アラート設定を保存しました")).to_be_visible()
            capture(provider, "alert", "提供者が設定した検証環境の上限と停止条件")
            call = invocation_headers(api, consumer)
            assert [api.get(path, headers=call).status_code for _ in range(3)] == [200, 200, 429]
            user.locator(".bell-button").click()
            expect(user.get_by_text("利用件数アラート", exact=True)).to_be_visible()
            notice = user.get_by_role("row").filter(has_text="在庫API更新予定")
            notice.get_by_role("button", name="既読にする").click()
            expect(notice.get_by_role("cell", name="既読", exact=True)).to_be_visible()
            expect(user.get_by_text("管理者からのお知らせ", exact=True)).to_be_visible()
            capture(user, "notices", "管理者・提供者・しきい値からの通知と個人の既読状態")
            navigate(user, "メトリクス")
            user.locator("summary").filter(has_text="検索条件").click()
            user.get_by_label("表示指標").select_option("denied")
            user.get_by_label("期間", exact=True).select_option("1")
            guide_page(user.get_by_label("表示指標"), "metrics-1")
            user.get_by_label("集計間隔").select_option("5")
            user.get_by_role("button", name="条件を適用").click()
            expect(user.get_by_role("heading", name="拒否件数")).to_be_visible()
            user.get_by_text("データを表で確認", exact=True).click()
            first_bucket = user.locator("td[title]").first
            local = expect_tokyo_time(first_bucket)
            expect(user.locator(".time-bar").first).to_have_attribute(
                "aria-label", re.compile(re.escape(local))
            )
            user.get_by_text("データを表で確認", exact=True).click()
            capture(user, "metrics", "利用者の拒否件数。直近1時間を5分間隔で表示")
            expect(user.get_by_role("heading", name="エラーが最も多い時間帯")).to_be_visible()
            investigate = user.get_by_role("button", name="この時間帯のログを開く")
            guide_page(investigate, "metrics-2")
            investigate.click()
            denied = user.get_by_role("row").filter(
                has=user.get_by_role("cell", name="429 クライアントエラー", exact=True)
            )
            expect(denied).to_contain_text("GET /items")
            expect_tokyo_time(denied.locator("td[title]"))
            capture(user, "access", "グラフから開いた同じ時間帯のアクセスログ")
            with user.expect_download() as saved:
                user.get_by_role("button", name="アクセスログをダウンロード").click()
            assert sorted(
                json.loads(line)["status"] for line in saved.value.path().read_text().splitlines()
            ) == [200, 200, 429]
            trace = denied.get_by_role("link").inner_text()
            denied.click()
            detail = user.get_by_role("table", name="呼び出しの詳細")
            expect(detail).to_contain_text("project_period_limit")
            expect(detail.get_by_role("row").filter(has_text="制限の種類")).to_contain_text(
                "プロジェクト別の期間上限"
            )
            navigate(user, "業務操作履歴")
            user.locator("summary").filter(has_text="検索条件").click()
            guide_page(user.locator("#audit-action"), "audit-1")
            user.get_by_label("リクエストID", exact=True).fill(trace)
            guide_page(user.get_by_label("リクエストID", exact=True), "audit-2")
            user.get_by_role("button", name="絞り込む").click()
            expect(user.get_by_text("呼び出し拒否", exact=True).last).to_be_visible()
            with user.expect_download() as audit_file:
                user.get_by_role("button", name="業務監査をダウンロード").click()
            assert json.loads(audit_file.value.path().read_text())["action"] == "invoke.denied"
            capture(user, "audit", "429のリクエストIDで照合した業務監査")
            for view, role in ((admin, "管理者"), (provider, "提供者"), (user, "利用者")):
                navigate(view, "利用状況")
                expect(view.locator(".recent-call")).to_have_count(3 if role == "利用者" else 0)
                expect(
                    view.locator(".stat").filter(has_text="直近24時間の呼び出し").locator("strong")
                ).to_have_text("3")
                capture(view, "home-" + role, role + "の利用状況。直近の呼び出し3件と429の記録")
            navigate(provider, "提供するAPI")
            provider.get_by_role("link", name="在庫", exact=True).click()
            provider.get_by_role("button", name="内容を編集").click()
            provider.get_by_label("API名", exact=True).fill("棚卸・在庫照会")
            provider.get_by_role("button", name="変更を保存").click()
            expect(provider.get_by_role("heading", name="棚卸・在庫照会")).to_be_visible()
            capture(provider, "renamed", "名称を変更した商品")
            provider.get_by_role("button", name="掲載を取り下げる").click()
            expect(provider.get_by_role("button", name="公開申請する")).to_be_visible()
            provider.get_by_role("button", name="APIを削除").click()
            expect(provider.get_by_text("APIを削除しました")).to_be_visible()
            expect(provider.locator("#portal-nav .rail-links [aria-current=page]")).to_have_text(
                "提供するAPI"
            )
            provider.locator("summary").filter(has_text="検索条件").click()
            provider.get_by_label("キーワードで検索").fill("棚卸・在庫照会")
            provider.get_by_role("button", name="検索", exact=True).click()
            expect(provider.get_by_role("heading", name="API一覧（0件）")).to_be_visible()
            expect(provider.get_by_role("link", name="棚卸・在庫照会", exact=True)).to_have_count(0)
            expect(provider.get_by_text("絞り込み中", exact=True)).to_be_visible()
            keyword = provider.get_by_label("キーワードで検索")
            if not keyword.is_visible():
                provider.locator("summary").filter(has_text="検索条件").click()
            expect(keyword).to_have_value("棚卸・在庫照会")
            capture(provider, "deleted", "削除した「棚卸・在庫照会」で検索した提供一覧は0件")
            assert api.get(path, headers=call).status_code == 404
        browser.close()


def test_portal_login_on_mobile(demo_url: str, request: pytest.FixtureRequest) -> None:
    """スマートフォンで本人確認すると別タブでもカタログを開け、ログアウトは両方に反映される。"""
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        token = page.request.post(demo_url + "/api/demo/consumer").json()["access_token"]
        context.route(
            "**/api/config",
            lambda route: route.fulfill(
                json={
                    "demo": False,
                    "client_id": "portal",
                    "identity_endpoint": demo_url + "/identity",
                }
            ),
        )
        operations = []

        def identity(route: Route) -> None:
            operation = route.request.headers["x-amz-target"].split(".")[-1]
            operations.append(operation)
            if operation == "InitiateAuth":
                route.fulfill(json={"ChallengeName": "SOFTWARE_TOKEN_MFA", "Session": "pending"})
            else:
                route.fulfill(json={"AuthenticationResult": {"RefreshToken": "fixture-refresh"}})

        context.route(
            "**/api/auth/session",
            lambda route: (
                route.fulfill(json={"access_token": token})
                if route.request.method == "POST"
                else route.continue_()
            ),
        )
        context.route("**/identity", identity)
        page.goto(demo_url + "/#/catalog")
        page.get_by_label("ユーザー名", exact=True).fill("member")
        page.get_by_label("パスワード", exact=True).fill("example-password")
        page.get_by_role("button", name="ログイン", exact=True).click()
        page.get_by_label("確認コード").fill("012345")
        page.get_by_role("button", name="確認してログイン").click()
        expect(page.get_by_role("heading", name="APIカタログ", exact=True)).to_be_visible()
        capture_image(request.node, "login", page, "signed-in", "認証後に戻ったカタログ")
        page.evaluate("sessionStorage.setItem('pkce', 'tab-only')")
        second = context.new_page()
        second.goto(demo_url + "/#/catalog", wait_until="commit")
        expect(second.get_by_role("heading", name="APIカタログ", exact=True)).to_be_visible(
            timeout=30000
        )
        assert second.evaluate("sessionStorage.getItem('pkce')") is None
        assert token not in second.evaluate("JSON.stringify(localStorage)")
        capture_image(
            request.node, "login", second, "signed-in-new-tab", "再ログインせずに別タブで開いたカタログ"
        )
        assert operations == ["InitiateAuth", "RespondToAuthChallenge"]
        second.get_by_role("button", name="ナビゲーション", exact=True).click()
        expect(second.get_by_label("画面・API・マニュアルを検索")).to_be_visible()
        second.get_by_label("個人メニュー").click()
        second.get_by_role("button", name="ログアウト").click()
        expect(second.get_by_role("heading", name="継手APIにログイン")).to_be_visible()
        expect(page.get_by_role("heading", name="継手APIにログイン")).to_be_visible()
        capture_image(
            request.node, "login", page, "signed-out-peer", "別タブのログアウトが反映された元のタブ"
        )
        page.reload()
        expect(page.get_by_label("ユーザー名", exact=True)).to_be_visible()
        assert page.url.startswith(demo_url + "/")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()


def test_old_browser_session_requires_sign_in(demo_url: str, request: pytest.FixtureRequest) -> None:
    """古い画面セッションが拒否されると保護された一覧を表示せず、再ログイン後に同じ一覧へ戻れる。"""
    from urllib.parse import parse_qs, urlsplit

    import httpx
    from playwright.sync_api import expect, sync_playwright

    from tests.support.catalog import FORM, headers
    from tests.support.catalog_journey import navigate

    name = "再ログインして確認する提供商品"
    with httpx.Client(base_url=demo_url, trust_env=False) as api:
        api.post(
            "/api/apis", headers=headers(api, "provider"), json={**FORM, "name": name}
        ).raise_for_status()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(demo_url)
        sign_in = page.get_by_role("button", name="提供チーム", exact=True)
        sign_in.click()
        navigate(page, "提供するAPI")
        inventory = page.url
        row = page.get_by_role("row").filter(has_text=name)
        expect(row).to_be_visible()

        def inventory_reads(url: str) -> bool:
            uri = urlsplit(url)
            return uri.path == "/api/catalog-page" and parse_qs(uri.query).get("inventory") == ["true"]

        reads = []
        page.on("request", lambda req: reads.append(req.url) if inventory_reads(req.url) else None)
        page.route(
            "**/api/me",
            lambda route: route.fulfill(status=401, json={"detail": "再度ログインしてください"}),
            times=1,
        )
        with page.expect_response(demo_url + "/api/me") as rejected:
            page.reload()
        assert rejected.value.status == 401
        expect(page.get_by_role("heading", name="継手APIにログイン", exact=True)).to_be_visible()
        expect(page.get_by_role("alert")).to_have_text("再度ログインしてください")
        expect(row).to_have_count(0)
        assert not reads, "ログイン前に提供商品の一覧を取得しました"
        assert page.evaluate("window.portalSession.getItem('access') === null"), (
            "[stale-browser-session-cleared] 拒否されたセッションが残っています"
        )
        capture_image(request.node, "login", page, "stale-session", "再ログインが必要なときの案内")

        with page.expect_response(lambda res: inventory_reads(res.url)) as restored:
            sign_in.click()
        assert restored.value.ok
        expect(page).to_have_url(inventory)
        expect(row).to_be_visible()
        expect(page.get_by_role("alert").filter(has_text="再度ログインしてください")).to_have_count(0)
        capture_image(request.node, "login", page, "sign-in-restored", "再ログイン後に戻った提供一覧")
        browser.close()


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390pxの明色で登録情報を伏せる。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("390pxの暗色で登録情報を伏せる。"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("1280pxの明色で登録情報を伏せる。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("1280pxの暗色で登録情報を伏せる。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440pxの明色で登録情報を伏せる。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("1440pxの暗色で登録情報を伏せる。"),
        ),
    ],
)
def test_mfa_registration_codes(
    demo_url: str, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """登録用QRを先に表示し、設定コードを開いてコピー・再収納してから登録できる。"""
    from playwright.sync_api import expect, sync_playwright

    secret = "JBSWY3DPEHPK3PXP"  # このテスト専用の固定値
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 844})
        page.add_init_script(f"localStorage.setItem('visual-mode', '{theme}');")

        def only_local(route: Route) -> None:
            if route.request.url.startswith(demo_url + "/"):
                route.continue_()
            else:
                route.abort()

        page.context.route("**/*", only_local)
        page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=demo_url)
        token = page.request.post(demo_url + "/api/demo/consumer").json()["access_token"]
        page.route(
            "**/api/config",
            lambda route: route.fulfill(
                json={"demo": False, "client_id": "portal", "identity_endpoint": demo_url + "/identity"}
            ),
        )
        operations = []
        responses = {
            "InitiateAuth": {"ChallengeName": "MFA_SETUP", "Session": "start"},
            "AssociateSoftwareToken": {"Session": "setup", "SecretCode": secret},
            "VerifySoftwareToken": {"Session": "verified", "Status": "SUCCESS"},
            "RespondToAuthChallenge": {"AuthenticationResult": {"RefreshToken": "fixture-refresh"}},
        }

        def identity(route: Route) -> None:
            operation = route.request.headers["x-amz-target"].split(".")[-1]
            operations.append(operation)
            route.fulfill(json=responses[operation])

        page.route(
            "**/api/auth/session",
            lambda route: (
                route.fulfill(json={"access_token": token})
                if route.request.method == "POST"
                else route.continue_()
            ),
        )
        page.route("**/identity", identity)
        page.goto(demo_url + "/#/home")
        page.get_by_label("ユーザー名", exact=True).fill("qr+demo@example.test")
        page.get_by_label("パスワード", exact=True).fill("example-password")
        page.get_by_role("button", name="ログイン", exact=True).click()

        qr = page.get_by_role("img", name="認証アプリ登録用のQRコード")
        expect(qr).to_be_visible()
        assert qr.evaluate("img => img.src.startsWith('data:image/png;base64,') && img.naturalWidth > 0")
        disclosure = page.get_by_text("設定コードを表示", exact=True)
        key = page.get_by_text(secret, exact=True)
        copy = page.get_by_role("button", name="設定コードをコピー")
        expect(key).to_be_hidden()
        expect(copy).to_be_hidden()
        expect(page.locator("html")).to_have_attribute("data-mode", theme)
        expect(page.get_by_label("確認コード")).to_have_value("")
        assert operations == ["InitiateAuth", "AssociateSoftwareToken"]
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        submit = page.get_by_role("button", name="登録してログイン", exact=True)
        mask = page.add_style_tag(
            content=".auth-qr, .auth-manual, .auth-form input {visibility: hidden}"
        )
        try:
            capture_scene(request.node, page, 435, 6.5, "preauth", submit)
            capture_image(
                request.node,
                f"login-{width}-{theme}",
                page,
                "mfa-qr",
                "認証アプリ登録の初期表示（登録情報をマスク）",
            )
        finally:
            mask.evaluate("style => style.remove()")
        page.get_by_label("確認コード").fill("012345")
        disclosure.click()
        expect(key).to_be_visible()
        copy.click()
        expect(page.get_by_text("✓ 設定コードをコピーしました。", exact=True)).to_be_visible()
        assert page.evaluate("navigator.clipboard.readText()") == secret
        disclosure.click()
        expect(key).to_be_hidden()
        expect(copy).to_be_hidden()
        expect(page.get_by_label("確認コード")).to_have_value("012345")
        submit.press("Enter")
        expect(page.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        expect(qr).to_have_count(0)
        assert operations == list(responses)
        browser.close()


def test_catalog_interest_screen(demo_url: str, request: pytest.FixtureRequest) -> None:
    """商品利用状況の設定と、管理者・提供リーダーの集計、履歴を照合する。"""
    from uuid import uuid4

    import httpx
    from playwright.sync_api import expect, sync_playwright

    from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset
    from tests.support.catalog_journey import navigate

    with httpx.Client(base_url=demo_url, trust_env=False) as api, sync_playwright() as pw:
        owner, administrator = (headers(api, role) for role in ("provider", "admin"))
        api.put(
            "/api/workspace/memberships",
            headers=administrator,
            json={"unit_id": "supply", "subject": "provider", "leader": True},
        ).raise_for_status()
        user = headers(api, "consumer")
        key, _, invoke = approved(api, owner, user)
        trace = (
            api.get(invoke, headers=invocation_headers(api, user))
            .raise_for_status()
            .headers["x-request-id"]
        )
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        visitor, admin, lead = (
            browser.new_page(viewport={"width": 1440, "height": 960}) for _ in range(3)
        )
        visitor.goto(demo_url)
        visitor.get_by_role("button", name="利用チーム", exact=True).click()
        expect(visitor.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        visitor.goto(demo_url + "/#/api/" + key)
        expect(visitor.get_by_role("heading", name=FORM["name"], exact=True)).to_be_visible()
        visitor.reload()
        expect(visitor.get_by_role("heading", name=FORM["name"], exact=True)).to_be_visible()
        question = "在庫を確認できるAPIを探したい"
        job = str(uuid4())
        api.post(
            "/api/chat", headers=user, json={"question": question, "job_id": job}
        ).raise_for_status()
        result = api.get("/api/chat", headers=user, params={"job_id": job}).raise_for_status().json()
        assert key in {item["id"] for item in result["products"]}
        other_question = "集配伝票を探したい"
        other_id = (
            api.post(
                "/api/apis",
                headers=owner,
                json={
                    **FORM,
                    "name": "集配伝票",
                    "slug": "dispatch-slip",
                    "summary": "集配伝票を照会する",
                },
            )
            .raise_for_status()
            .json()["id"]
        )
        publish_asset(api, "/api/apis/" + other_id, owner).raise_for_status()
        other_job = str(uuid4())
        api.post(
            "/api/chat", headers=user, json={"question": other_question, "job_id": other_job}
        ).raise_for_status()
        other_result = (
            api.get("/api/chat", headers=user, params={"job_id": other_job}).raise_for_status().json()
        )
        other_keys = {item["id"] for item in other_result["products"]}
        assert other_id in other_keys and key not in other_keys
        admin.goto(demo_url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        expect(admin.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        navigate(admin, "部署")
        admin.get_by_role("link", name="部署を作成").click()
        admin.get_by_label("名称", exact=True).fill("集計試験部署")
        admin.get_by_label("識別子", exact=True).fill("interest-sales")
        choices = admin.get_by_label("商品利用状況を閲覧できる人")
        expect(choices.locator("option"), "[interest-policy-options]").to_have_text(
            ["管理者のみ", "管理者とこの所属のリーダー", "管理者とこの所属の全員"]
        )
        for mode in ("members", "leaders", "off"):
            choices.select_option(mode)
            admin.get_by_role("button", name="保存", exact=True).click()
            admin.get_by_role("link", name="部署を編集").click()
            assert choices.input_value() == mode
        capture_image(
            request.node, "interest", admin, "interest-department-policy", "部署の集計範囲を編集"
        )
        navigate(admin, "属性一覧")
        admin.get_by_role("link", name="項目を追加").click()
        admin.get_by_label("項目名").fill("集計試験属性")
        admin.get_by_label("キー", exact=False).fill("interest-kind")
        admin.get_by_role("button", name="保存", exact=True).click()
        navigate(admin, "集計試験属性")
        admin.get_by_role("link", name="値を追加").click()
        admin.get_by_label("名称", exact=True).fill("集計試験の値")
        admin.get_by_label("識別子", exact=True).fill("interest-segment")
        choices.select_option("leaders")
        with admin.expect_response(
            lambda response: (
                response.request.method == "PUT"
                and response.url.endswith("/api/workspace/units/interest-segment")
            )
        ) as saved:
            admin.get_by_role("button", name="保存", exact=True).click()
        assert saved.value.ok
        workspace = api.get("/api/workspace", headers=administrator).raise_for_status().json()["units"]
        assert (
            next(item for item in workspace if item["id"] == "interest-segment")["interest_access"]
            == "leaders"
        )
        lead.goto(demo_url)
        lead.get_by_role("button", name="提供チーム", exact=True).click()
        for page, scope, totals in (
            (admin, "*", "登録ユーザー 4 人　アクティブユーザー 3 人"),
            (lead, "supply", "登録ユーザー 1 人　アクティブユーザー 1 人"),
        ):
            suffix = "catalog-interest" if scope == "*" else "catalog-interest-provider"
            for width, mode in ((1440, "light"), (1440, "dark"), (390, "light"), (390, "dark")):
                page.set_viewport_size({"width": width, "height": 844})
                page.get_by_label("表示モード").select_option(mode)
                expect(page.locator("html")).to_have_attribute("data-mode", mode)
                if (width, mode) == (1440, "light"):
                    navigate(page, "商品利用状況")
                else:
                    # 初回のメニュー導線は上で検査済み。幅変更直後は既存の公開ルートから
                    # 集計画面を開き、メニューの開閉をこの表示条件の判定に混ぜない。
                    page.goto(demo_url + "/#/catalog-interest")
                expect(page.get_by_label("集計範囲")).to_have_value(scope)
                page.get_by_label("集計期間").select_option("7")
                page.get_by_role("button", name="条件を適用", exact=True).click()
                expect(page.get_by_text(totals, exact=True)).to_be_visible()
                products = page.get_by_role("table", name="商品別の利用状況")
                history = page.get_by_role("table", name="閲覧・検索履歴")
                expect(history).to_have_count(0)
                expect(products).not_to_contain_text(question)
                item = products.get_by_role("row").filter(has_text=FORM["name"])
                expect(item.get_by_role("cell"), "[interest-product-totals]").to_have_text(
                    ["2", "1", "1"]
                )
                name = f"{suffix}-{width}-{mode}"
                capture_image(request.node, "interest", page, name + "-summary", "商品別の集計")
                item.get_by_role("button", name=FORM["name"], exact=True).click()
                row = history.get_by_role("row").filter(has_text="consumer").filter(has_text="詳細閲覧")
                expect(row).to_have_count(2)
                expect(row.first.get_by_role("cell").nth(2), "[interest-original-project]").to_have_text(
                    "finance"
                )
                expect(history.get_by_role("row").filter(has_text=question)).to_contain_text("finance")
                expect(history).not_to_contain_text(other_question)
                expect(history).not_to_contain_text(trace)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                capture_image(request.node, "interest", page, name + "-detail", "選択した商品の明細")
                if (width, mode) == (1440, "light"):
                    capture_image(request.node, "interest", page, suffix, "商品別の集計と明細")
                page.goto(demo_url + "/#/logs")
                expect(page.get_by_role("heading", name="アクセスログ", exact=True)).to_be_visible()
                expect(history).to_have_count(0)
                expect(page.get_by_text(question, exact=True)).to_have_count(0)
                expect(page.get_by_text(other_question, exact=True)).to_have_count(0)
        navigate(admin, "商品利用状況")
        admin.get_by_role("table", name="商品別の利用状況").get_by_role(
            "button", name="集配伝票", exact=True
        ).press("Enter")
        other_history = admin.get_by_role("table", name="閲覧・検索履歴")
        expect(other_history).to_contain_text(other_question)
        expect(other_history).not_to_contain_text(question)
        navigate(admin, "監査履歴")
        expect(
            admin.get_by_role("table", name="監査履歴一覧").get_by_role("link", name=trace, exact=True)
        ).to_be_visible()
        expect(admin.get_by_role("table", name="閲覧・検索履歴")).to_have_count(0)
        for unrelated in (question, other_question):
            expect(admin.get_by_text(unrelated, exact=True)).to_have_count(0)
        capture_image(
            request.node,
            "interest",
            admin,
            "interest-audit-separation",
            "商品利用状況と分離した監査履歴",
        )

        def set_interest_access(unit: str, kind: str, name: str, level: str) -> None:
            saved = api.put(
                "/api/workspace/units/" + unit,
                headers=administrator,
                json={"kind": kind, "name": name, "interest_access": level},
            ).raise_for_status()
            assert saved.json()["interest_access"] == level

        member_units = (
            ("interest-sales", "department", "集計試験部署"),
            ("interest-segment", "interest-kind", "集計試験の値"),
        )
        for unit, kind, name in member_units:
            api.put(
                "/api/workspace/memberships",
                headers=administrator,
                json={"unit_id": unit, "subject": "consumer", "leader": False},
            ).raise_for_status()
            set_interest_access(unit, kind, name, "members")
        # 所属の設定前と後で別の実閲覧を記録する。設定後の1回だけが新しい所属にひも付く。
        browse_heading = visitor.get_by_role("heading", name=FORM["name"], exact=True)
        with visitor.expect_response(
            lambda response: (
                response.url.endswith("/api/apis/" + key) and response.request.method == "GET"
            )
        ) as view:
            visitor.reload()
        assert view.value.ok
        expect(browse_heading).to_be_visible()
        for denied_scope, level, shown_scope in (
            (None, "members", "interest-sales"),
            (member_units[0], "leaders", "interest-segment"),
            (member_units[1], "off", "interest-sales"),
        ):
            if denied_scope is not None:
                for unit, kind, name in member_units:
                    set_interest_access(
                        unit, kind, name, level if unit == denied_scope[0] else "members"
                    )
            navigate(visitor, "アクセスログ")
            navigate(visitor, "商品利用状況")
            selector = visitor.get_by_label("集計範囲")
            expected = {shown_scope} if denied_scope else {row[0] for row in member_units}
            assert (
                set(selector.locator("option").evaluate_all("items => items.map(item => item.value)"))
                == expected
            )
            selector.select_option(shown_scope)
            with visitor.expect_response(
                lambda response: (
                    "/api/catalog-interest?" in response.url
                    and f"scope={shown_scope}&" in response.url + "&"
                )
            ) as scoped:
                visitor.get_by_role("button", name="条件を適用", exact=True).press("Enter")
            assert scoped.value.ok and scoped.value.json()["scope"] == shown_scope
            products = visitor.get_by_role("table", name="商品別の利用状況")
            item = products.get_by_role("row").filter(has_text=FORM["name"])
            expect(item.get_by_role("cell")).to_have_text(["1", "1", "0"])
            item.get_by_role("button", name=FORM["name"], exact=True).press("Enter")
            history = visitor.get_by_role("table", name="閲覧・検索履歴")
            for width, mode in ((390, "light"), (390, "dark"), (1440, "light"), (1440, "dark")):
                visitor.set_viewport_size({"width": width, "height": 844})
                visitor.get_by_label("表示モード").select_option(mode)
                expect(visitor.locator("html")).to_have_attribute("data-mode", mode)
                assert (
                    set(
                        selector.locator("option").evaluate_all("items => items.map(item => item.value)")
                    )
                    == expected
                )
                expect(selector).to_have_value(shown_scope)
                rows = history.locator("tbody tr")
                expect(rows).to_have_count(1)
                expect(rows.first).to_contain_text("詳細閲覧")
                expect(history).not_to_contain_text(question)
                capture_image(
                    request.node,
                    "interest",
                    visitor,
                    f"interest-member-{level}-{width}-{mode}",
                    "公開条件の変更後に選べる範囲と、その範囲で実際に記録された商品閲覧",
                )
        browser.close()


def test_close_result_banner_keeps_draft(demo_url: str, request: pytest.FixtureRequest) -> None:
    """明暗で成功・エラーを読み分け、閉じても入力が残り、次の操作結果を表示できる。"""
    import httpx
    from playwright.sync_api import Page, expect, sync_playwright

    from tests.e2e.browser.test_theme_contract import contrast
    from tests.support.catalog import FORM, headers
    from tests.support.catalog_journey import navigate

    appearances: dict[tuple[str, str, str], str] = {}

    def verify_notice(page: Page, role: str, banner: Locator, message: Locator, close: Locator) -> None:
        mode = page.get_by_label("表示モード")
        phase = "login" if page.locator(".login").count() else "portal"
        initial = mode.input_value()
        for theme in ("light", "dark"):
            mode.select_option(theme)
            expect(page.locator("html")).to_have_attribute("data-mode", theme)
            assert banner.evaluate("element => getComputedStyle(element).colorScheme") == theme
            colors = banner.evaluate("element => getComputedStyle(element).backgroundColor")
            assert colors != "rgba(0, 0, 0, 0)"
            text_ratio, close_ratio = contrast(message), contrast(close)
            assert min(text_ratio, close_ratio) >= 4.5, (
                f"[status-banner-contrast] {phase}/{theme}/{role}の文字を読める"
            )
            close.hover()
            hover_ratio = contrast(close)
            assert hover_ratio >= 4.5
            pair = (phase, theme, "alert" if role == "status" else "status")
            if pair in appearances:
                assert colors != appearances[pair], (
                    f"[status-banner-state] {phase}/{theme}の成功と失敗を同じ背景にしない"
                )
            key = (phase, theme, role)
            if key not in appearances:
                request.node.user_properties.append(
                    (
                        "finding",
                        f"{phase}/{theme}/{role}：本文 {text_ratio:.2f}:1、"
                        f"閉じる {close_ratio:.2f}:1、ホバー {hover_ratio:.2f}:1",
                    )
                )
                if phase == "portal":
                    capture_image(
                        request.node,
                        "result-banner",
                        banner,
                        f"notice-{theme}-{role}",
                        "操作結果と閉じるボタン",
                    )
            appearances[key] = colors
        mode.select_option(initial)
        expect(page.locator("html")).to_have_attribute("data-mode", initial)

    def dismiss(page: Page, message: str, role: str, field: Locator, *, keyboard: bool = False) -> None:
        banner = page.locator(".notice")
        result = banner.get_by_role(role)
        expect(result).to_have_text(message)
        close = banner.get_by_role("button", name="メッセージを閉じる", exact=True)
        expect(close).to_have_text("×")
        draft = field.input_value()
        assert draft
        verify_notice(page, role, banner, result, close)
        expect(field).to_have_value(draft)
        assert close.evaluate(
            "el => el.getBoundingClientRect().left >= "
            "el.previousElementSibling.getBoundingClientRect().right"
        )
        if keyboard:
            close.press("Enter")
            expect(page.locator(".content h1, .login h1")).to_be_focused()
        else:
            close.click()
        expect(banner, "[banner-dismiss-current-only] 閉じた結果が残っています").to_have_count(0)
        expect(field).to_have_value(draft)

    with sync_playwright() as pw, httpx.Client(base_url=demo_url, trust_env=False) as api:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        login = browser.new_page(viewport={"width": 390, "height": 844})
        login.route(
            "**/api/config",
            lambda route: route.fulfill(
                json={"demo": False, "client_id": "portal", "identity_endpoint": demo_url + "/identity"}
            ),
        )

        def identity(route: Route) -> None:
            operation = route.request.headers["x-amz-target"].split(".")[-1]
            body = route.request.post_data_json
            if operation == "ForgotPassword":
                assert body["Username"] == "sample@example.test"
                route.fulfill(json={})
            elif operation == "ConfirmForgotPassword" and body["ConfirmationCode"] == "654321":
                route.fulfill(json={})
            elif operation == "ConfirmForgotPassword":
                route.fulfill(status=400, json={"__type": "CodeMismatchException"})
            else:
                assert operation == "InitiateAuth", operation
                route.fulfill(status=400, json={"__type": "UserNotFoundException"})

        # 認証サービスの応答だけを合成し、パスワード再設定の画面は実ブラウザーで操作する。
        login.route(demo_url + "/identity", identity)
        login.goto(demo_url)
        username = login.get_by_label("ユーザー名")
        login.get_by_role("button", name="パスワードを忘れた方").click()
        username.fill("sample@example.test")
        login.get_by_role("button", name="確認コードを送信").click()
        code = login.get_by_label("確認コード", exact=True)
        passwords = (
            login.get_by_label("新しいパスワード", exact=True),
            login.get_by_label("新しいパスワード（確認）", exact=True),
        )
        reset = login.get_by_role("button", name="パスワードを再設定")
        code.fill("123456")
        for password in passwords:
            password.fill("Synthetic-only123!")
        reset.click()
        error = "確認コードが一致しません。最新のコードを入力してください。"
        expect(login.locator(".notice").get_by_role("alert")).to_have_text(error)
        code.fill("654321")
        dismiss(login, error, "alert", code)
        for password in passwords:
            password.fill("Synthetic-only123!")
        reset.click()
        success = "パスワードを再設定しました。新しいパスワードでログインしてください。"
        expect(login.locator(".notice").get_by_role("status")).to_have_text(success)
        username.fill("sample@example.test")
        dismiss(login, success, "status", username, keyboard=True)
        login.get_by_label("パスワード", exact=True).fill("Synthetic-only123!")
        login.get_by_role("button", name="ログイン", exact=True).click()
        expect(login.locator(".notice").get_by_role("alert")).to_have_text(
            "ユーザー名とパスワードを確認してください。"
        )
        login.close()

        profile = browser.new_page()
        profile.goto(demo_url)
        profile.get_by_role("button", name="管理者", exact=True).click()
        navigate(profile, "自分のプロフィール")
        profile.get_by_label("氏名（必須）").fill("試験 太郎")
        display = profile.get_by_label("表示名（任意）")
        display.fill("試験利用者")
        save = profile.get_by_role("button", name="保存する", exact=True)
        save.click()
        expect(profile.locator(".notice").get_by_role("status")).to_have_text(
            "プロフィールを保存しました"
        )
        display.fill("入力を続けた表示名")
        dismiss(profile, "プロフィールを保存しました", "status", display, keyboard=True)

        save.click()
        expect(profile.locator(".notice").get_by_role("status")).to_have_text(
            "プロフィールを保存しました"
        )
        admin, owner = (headers(api, role) for role in ("admin", "provider"))
        endpoint = "/api/me/profile"
        assert api.get(endpoint, headers=admin).raise_for_status().json()["display_name"] == (
            "入力を続けた表示名"
        )

        # ボードの競合は入力欄付きエラーでなく全画面共通の結果として通知する。
        asset = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
        item = "/api/apis/" + asset["id"]
        pending = (
            api.put(item + "/publication", params={"published": True}, headers=owner)
            .raise_for_status()
            .json()
        )
        navigate(profile, "自分の対応待ち")
        pending_card = profile.get_by_role("region", name="要対応", exact=True).get_by_role(
            "button", name=re.compile("公開承認依頼")
        )
        pending_card.click()
        detail = profile.get_by_role("region", name="タスク詳細")
        detail.get_by_label("判断理由").fill("手元の審査")
        decided = api.post(
            item + "/publication-decisions",
            headers=admin,
            json={"approved": True, "reason": "別の担当が承認", "revision": pending["revision"]},
        )
        assert decided.raise_for_status().json()["published"]
        profile.once("dialog", lambda dialog: dialog.accept())
        detail.get_by_role("button", name="この段階を承認", exact=True).click()
        conflict = "公開申請が更新されました。再読み込みしてください　最新のタスクを表示しました。"
        # 詳細を閉じて一覧に戻り、履歴遷移後のバナーとフォームを検証する。
        expect(profile).to_have_url(demo_url + "/#/tasks")
        expect(detail).to_have_count(0)
        expect(profile.locator("#app")).not_to_have_attribute("aria-busy", "true")
        expect(profile.locator(".notice").get_by_role("alert")).to_have_text(conflict)
        search = profile.get_by_role("searchbox", name="画面・API・マニュアルを検索")
        search.fill("在庫")
        capture_image(
            request.node, "result-banner", profile, "close-current-result", "入力欄と閉じるボタン"
        )
        dismiss(profile, conflict, "alert", search, keyboard=True)
        assert set(appearances) == {
            (phase, theme, role)
            for phase in ("login", "portal")
            for theme in ("light", "dark")
            for role in ("status", "alert")
        }
        expect(profile.get_by_role("region", name="完了", exact=True)).to_contain_text("公開承認依頼")
        assert api.get(item, headers=owner).raise_for_status().json()["published"]
        browser.close()


VIEWS = tuple(
    pytest.param(
        width,
        theme,
        id=variant,
        marks=pytest.mark.case_detail(f"{width}pxの{theme}で相談から受付を確認する。"),
    )
    for variant, width, theme in DEFAULT_CAPTURE_CASES
)


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_chapter03_chat_candidates_and_local_receipt(
    tmp_path: Path, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """相談した本人の同じ応答に候補と未該当を示し、明示した問い合わせだけ受け付ける。"""
    import httpx
    from playwright.sync_api import expect, sync_playwright

    from tests.e2e.browser.test_requirement_flows import publish
    from tests.support.catalog import FORM, headers

    assert width in (390, 1280, 1440)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CHAT_")}
    env.update(TSUGITE_DEMO="1", DATABASE_URL=f"sqlite:///{tmp_path / 'chat-demo.db'}")
    env.pop("AWS_LAMBDA_FUNCTION_NAME", None)
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        owner, user = (headers(api, role) for role in ("provider", "consumer"))
        names = ("合成倉庫在庫", "合成棚卸し在庫")
        expected = {
            publish(api, owner, {**FORM, "slug": slug, "name": name, "summary": summary})[1]["id"]
            for slug, name, summary in (
                ("scene-stock", names[0], "SKU別の倉庫在庫を確認します。"),
                ("scene-stock-diff", names[1], "棚卸しと実際の在庫の差を確認します。"),
            )
        }
        draft = (
            api.post(
                "/api/apis",
                headers=owner,
                json={
                    **FORM,
                    "slug": "scene-draft-stock",
                    "name": "合成の未公開在庫",
                    "summary": "在庫を確認する未公開原稿",
                },
            )
            .raise_for_status()
            .json()["id"]
        )
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.goto(url)
            page.get_by_role("button", name="利用チーム", exact=True).click()
            expect(page.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
            page.get_by_label("表示モード", exact=True).select_option(theme)
            expect(page.locator("html")).to_have_attribute("data-mode", theme)
            page.get_by_role("link", name="チャットで質問する").press("Enter")
            expect(page.get_by_role("heading", level=1, name="チャット", exact=True)).to_be_visible()
            history = page.get_by_role("log", name="会話")
            question = page.get_by_label("質問", exact=True)
            catalog_text, handoff_text = (
                "在庫を確認できるAPIを探して",
                "月面探査車の走行距離を取得できるAPIを探して",
            )
            expect(history).to_be_empty()
            expect(question).to_have_value("")
            expect(page.get_by_role("heading", name="質問の例")).to_be_visible()
            capture_scene(request.node, page, 437, 0, "consumer", question)

            held: list[Route] = []
            sent: list[dict[str, object]] = []

            def observe(req: Request) -> None:
                if req.method == "POST" and urlsplit(req.url).path == "/api/inquiries":
                    sent.append(req.post_data_json)

            def is_chat(response: Response, method: str) -> bool:
                return response.request.method == method and urlsplit(response.url).path == "/api/chat"

            def start(question_text: str) -> None:
                question.fill(question_text)
                page.get_by_role("button", name="質問を送信", exact=True).press("Enter")

            page.on("request", observe)
            page.route("**/api/chat", lambda route: held.append(route), times=1)
            start(catalog_text)
            catalog = history.locator("article.chat-turn").filter(has_text=catalog_text)
            pending = catalog.get_by_role("status")
            expect(pending).to_have_text("回答を準備しています…")
            assert len(held) == 1 and held[0].request.post_data_json["question"] == catalog_text
            assert not sent
            capture_scene(request.node, page, 437, 4, "consumer", pending)
            capture_image(
                request.node,
                f"chapter03/{width}-{theme}",
                page,
                "chat-local-waiting",
                "同じ相談の回答を準備中",
            )

            with page.expect_response(lambda r: is_chat(r, "GET")) as catalog_result:
                with page.expect_response(lambda r: is_chat(r, "POST")) as accepted:
                    held[0].continue_()
                submitted = accepted.value
                assert submitted.status == 202
                catalog_id = submitted.json()["job_id"]
                assert catalog_id == submitted.request.post_data_json["job_id"]
            result = catalog_result.value
            assert parse_qs(urlsplit(result.url).query)["job_id"] == [catalog_id]
            answer = result.json()
            assert answer["kind"] == "catalog" and {row["id"] for row in answer["products"]} == expected
            candidates = catalog.locator('a[href^="#/api/"]')
            expect(candidates).to_have_count(2)
            for name in names:
                expect(catalog.get_by_role("link", name=re.compile(name))).to_be_visible()
            assert {row.get_attribute("href") for row in candidates.all()} == {
                f"#/api/{key}" for key in expected
            }
            expect(catalog.locator(f'a[href="#/api/{draft}"]')).to_have_count(0)
            expect(pending).to_have_count(0)
            capture_scene(
                request.node,
                page,
                437,
                6,
                "consumer",
                catalog.get_by_role("link", name=re.compile(names[0])),
            )
            capture_image(
                request.node,
                f"chapter03/{width}-{theme}",
                page,
                "chat-local-candidates",
                "同じ回答で比較できる公開2候補",
            )

            with page.expect_response(lambda r: is_chat(r, "GET")) as handoff_result:
                with page.expect_response(lambda r: is_chat(r, "POST")) as handoff_accepted:
                    start(handoff_text)
                unmatched_id = handoff_accepted.value.json()["job_id"]
                assert unmatched_id != catalog_id
                assert unmatched_id == handoff_accepted.value.request.post_data_json["job_id"]
            unmatched = handoff_result.value
            assert parse_qs(urlsplit(unmatched.url).query)["job_id"] == [unmatched_id]
            no_match = unmatched.json()
            assert (
                no_match["kind"] in {"empty", "outside"}
                and not no_match["products"]
                and not no_match["guides"]
            )
            turn = history.locator("article.chat-turn").filter(has_text=handoff_text)
            handoff = turn.get_by_role("button", name="この質問を運営に送信", exact=True)
            expect(handoff).to_be_visible()
            expect(turn.locator(".chat-source")).to_have_count(0)
            expect(candidates).to_have_count(2)
            assert not sent and api.get("/api/inquiries", headers=user).raise_for_status().json() == []
            capture_scene(request.node, page, 437, 11, "consumer", handoff)

            with page.expect_response(
                lambda r: r.request.method == "POST" and urlsplit(r.url).path == "/api/inquiries"
            ) as accepted_inquiry:
                handoff.press("Enter")
            recorded = accepted_inquiry.value
            receipt_id = recorded.json()["inquiry_id"]
            assert receipt_id in (sent[0]["inquiry_id"], str(sent[0]["inquiry_id"]).replace("-", ""))
            assert recorded.ok and len(sent) == 1 and sent[0]["question"] == handoff_text
            receipt = turn.get_by_role("status")
            expect(receipt).to_have_text(f"問い合わせを受け付けました。受付番号 {receipt_id}")
            expect(handoff).to_have_count(0)
            expect(candidates).to_have_count(2)
            capture_scene(request.node, page, 437, 15, "consumer", receipt)
            capture_image(
                request.node,
                f"chapter03/{width}-{theme}",
                page,
                "chat-local-receipt",
                "本人の会話と同じ受付番号",
            )
            page.get_by_role("link", name="自分の問い合わせ", exact=True).click()
            ticket = page.get_by_role("row").filter(has_text=handoff_text)
            expect(ticket.get_by_role("rowheader", name=receipt_id, exact=True)).to_be_visible()
            expect(ticket).to_have_count(1)
            expect(ticket).to_contain_text("回答待ち")
        finally:
            browser.close()
