"""商品登録から利用までの共通テスト操作を提供する。"""

import os
import re
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager, suppress
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Locator, Page, expect, sync_playwright
from pytest_given import given, then, when

from tests.support.guide_pages import guide_page
from tests.support.portal_server import ROOT
from tests.support.screenshots import capture_image
from tests.support.video import detail as video_detail


@contextmanager
def browser_evidence(
    case: pytest.Item, mode: str, provider: Page, consumer: Page
) -> Iterator[Callable[[Page | Locator, str, str], None]]:
    def capture(view: Page | Locator, name: str, caption: str) -> None:
        capture_image(case, mode, view, name, caption)

    try:
        yield capture
    except Exception:
        for name, page in (("提供者", provider), ("利用者", consumer)):
            with suppress(Exception):
                capture(page, "failure-" + name, "失敗時の" + name + "画面")
        raise


def open_guide_action(page: Page, article: str, screen: str) -> None:
    """ポータルのガイドを入口に、利用者に案内された業務画面へ進む。"""
    navigate(page, "使い方ガイド")
    page.locator("#guide-grid").get_by_role("link", name=article, exact=True).click()
    page.locator(".guide-article").get_by_role("button", name=f"「{screen}」を開く", exact=True).click()


def confirm_credential_options(page: Page) -> None:
    """選んだプロジェクトの発行条件が再取得され、入力を再開できるまで待つ。"""
    project = page.get_by_label("発行先プロジェクト").input_value()
    with page.expect_response("**/api/credentials/options?project=*") as loaded:
        page.get_by_role("button", name="発行条件を確認", exact=True).click()
    assert loaded.value.ok
    assert parse_qs(urlsplit(loaded.value.url).query)["project"] == [project]
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")


def choose_view(page: Page, identifier: str, key: str) -> None:
    """広い画面ではタブを、狭い画面では同じ値の選択欄を操作する。"""
    choice = page.locator("#" + identifier)
    choice.wait_for(state="attached")
    if choice.is_visible():
        choice.select_option(key)
    else:
        page.locator(f"#{identifier}-tab-{key}").press("Enter")
    expect(choice).to_have_value(key)


def open_product_page(page: Page, label: str) -> None:
    """商品名の下のページをキーボードで選び、遷移後の現在地を確認する。"""
    tabs = page.get_by_role("navigation", name="商品の情報", exact=True)
    link = tabs.get_by_role("link", name=label, exact=True)
    link.press("Enter")
    expect(link, "[catalog-page-selected]").to_have_attribute("aria-current", "page")


def navigate(page: Page, label: str) -> None:
    if label == "自分のプロフィール":
        page.get_by_label("個人メニュー", exact=True).click()
        page.get_by_role("link", name=label, exact=True).click()
        expect(page.get_by_role("heading", name=label, exact=True)).to_be_visible()
        return
    toggle = page.get_by_role("button", name="ナビゲーション", exact=True)
    expect(toggle).to_be_visible()
    if toggle.get_attribute("aria-expanded") == "false":
        toggle.click()
    rail = page.get_by_role("navigation", name="ポータル", exact=True)
    directory = rail.locator(".rail-directory")
    if not directory.evaluate("el => el.open"):
        directory.locator("summary").first.click()
    target = directory.get_by_role("link", name=label, exact=True)
    if not target.is_visible():
        groups = {
            "APIを探す": ("ホーム", "APIカタログ", "チャット", "使い方ガイド"),
            "APIを使う": ("APIクライアント", "APIキー", "利用状況", "アクセスログ"),
            "APIを提供する": ("提供するAPI", "届いた申請"),
            "タスク": ("自分の対応待ち", "自分の申請", "通知", "問い合わせ"),
        }
        group = next((name for name, labels in groups.items() if label in labels), "組織・管理")
        disclosure = rail.get_by_role("link", name=group, exact=True)
        if disclosure.get_attribute("aria-expanded") != "true":
            disclosure.click()
        expect(target).to_be_visible()
    href = target.get_attribute("href")
    assert href, label
    with page.expect_response(lambda response: response.url.endswith("/me")):
        target.click()
    expect(page).to_have_url(re.compile(re.escape(href) + r"(?:\?.*)?$"))
    expect(page.locator("#portal-nav .rail-links [aria-current=page]")).to_have_text(label)
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")


def inspect_operation(page: Page, operation: str) -> Locator:
    """申請前の操作を開き、応答仕様だけが読め、実行できないことを確認する。"""
    expect(page.get_by_role("heading", name="API操作一覧")).to_be_visible()
    item = page.locator(".doc-operation", has_text=operation)
    if item.get_attribute("open") is None:
        item.locator("summary").first.click()
    expect(item.get_by_role("heading", name="レスポンス")).to_be_visible()
    expect(item.get_by_text("呼び出しには利用申請の承認が必要です。")).to_be_visible()
    expect(item.get_by_role("button", name="短期認証で呼び出す")).to_have_count(0)
    return item


def submit_application(page: Page) -> None:
    """利用申請の登録と一覧の読み込みが完了してから結果を調べる。"""
    with page.expect_response(
        lambda response: response.request.method == "POST" and response.url.endswith("/requests")
    ) as submitted:
        page.get_by_role("button", name="申請する").click()
    assert submitted.value.ok, submitted.value.status
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true", timeout=30000)


def restore_cognito_session(page: Page, url: str, token: str) -> None:
    """本人照会の成功と認証済み画面の描画を確認してから操作を始める。"""
    page.evaluate("(token) => window.portalSession.setItem('access', token)", token)
    with page.expect_response(url + "/api/me") as me:
        page.reload()
    assert me.value.status == 200
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_be_visible()


def restore_cookie(page, url, value):
    page.context.add_cookies(
        [
            {
                "name": "__Host-tsugite-session",
                "value": value,
                "domain": urlsplit(url).hostname,
                "path": "/",
                "secure": True,
                "httpOnly": True,
                "sameSite": "Strict",
            }
        ]
    )


def approve_in_browser(browser, owner, url, title, tokens=None, cookies=None):
    expect(owner.get_by_role("button", name="公開申請を取り下げる")).to_be_visible()
    admin = browser.new_page()
    if cookies:
        restore_cookie(admin, url, cookies["administrator"])
    admin.goto(url)
    if tokens:
        restore_cognito_session(admin, url, tokens["administrator"])
    else:
        admin.get_by_role("button", name="管理者", exact=True).click()
    navigate(admin, "届いた申請")
    admin.get_by_role("link", name=title, exact=True).click()
    admin.get_by_label("判断理由").fill("用途と接続仕様を確認")
    admin.once("dialog", lambda dialog: dialog.accept())
    admin.get_by_role("button", name="この段階を承認", exact=True).click()
    expect(admin.get_by_role("button", name="この段階を承認")).to_have_count(0)
    admin.close()
    owner.reload()


def invoke_existing_stock(page: Page, item: Locator, url: str, status: int) -> tuple[Locator, str]:
    """開いた在庫操作で同じ SKU を送り、実際の HTTP 結果と表示された ID を照合する。"""
    with page.expect_response(
        lambda response: response.url == url and response.request.method == "GET"
    ) as invoked:
        item.get_by_role("button", name="認証して実行", exact=True).click()
    response = invoked.value
    assert response.status == status, "[stock-existing-grant-http]"
    trace = response.headers.get("x-request-id")
    assert trace
    output = item.locator("pre[aria-live]")
    expect(output).to_contain_text(f"HTTP {status}")
    expect(output).to_contain_text(trace)
    return output, trace


def catalog_journey(
    url: str,
    case: pytest.Item,
    tokens: dict[str, str] | None = None,
    consumer_subject: str = "consumer",
    cookies: dict[str, str] | None = None,
) -> None:
    with sync_playwright() as playwright, ExitStack() as evidence:
        browser = playwright.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH") or None,
            args=["--no-zygote", "--disable-gpu", "--disable-software-rasterizer"],
        )
        provider = browser.new_page()
        consumer = browser.new_page(viewport={"width": 390, "height": 844})
        capture = evidence.enter_context(
            browser_evidence(case, "cognito" if tokens else "demo", provider, consumer)
        )
        remote_requests = []
        for page in (provider, consumer):
            page.on(
                "request",
                lambda r: (
                    remote_requests.append(r.url)
                    if r.url.startswith(("http://", "https://")) and not r.url.startswith(url + "/")
                    else None
                ),
            )
            page.goto(url)
        with given("提供チームがOpenAPIと接続先を登録して公開する"):
            if tokens:
                for page, identity in ((provider, "owner"), (consumer, "user")):
                    if cookies:
                        restore_cookie(page, url, cookies[identity])
                    restore_cognito_session(page, url, tokens[identity])
            else:
                provider.get_by_role("button", name="提供チーム", exact=True).click()
            navigate(provider, "提供するAPI")
            provider.get_by_role("button", name="APIを登録", exact=True).click()
            provider.locator("#name").fill("棚卸API")
            provider.get_by_label("API識別名（必須）", exact=True).fill("stock-lookup")
            provider.get_by_role("button", name="商品説明へ", exact=True).press("Enter")
            provider.get_by_label("用途・説明").fill("倉庫の在庫を照会する")
            provider.get_by_role("button", name="接続先と仕様へ", exact=True).press("Enter")
            provider.get_by_label("検証の接続先").select_option("sample-sandbox")
            provider.get_by_label("本番の接続先", exact=True).select_option("sample-production")
            provider.get_by_label("OpenAPIファイル").set_input_files(
                ROOT / "docs/examples/stock.openapi.json"
            )
            provider.get_by_role("button", name="下書きを保存").click()
            expect(provider.get_by_role("button", name="公開申請する")).to_be_visible()
            capture(provider, "draft", "提供者が保存した公開前の下書き")
            provider.get_by_role("button", name="公開申請する").click()
            approve_in_browser(browser, provider, url, "棚卸API", tokens, cookies)
            expect(provider.get_by_role("button", name="掲載を取り下げる")).to_be_visible(timeout=30000)
            capture(provider, "01-published", "提供者が公開した棚卸APIとOpenAPIの操作仕様")
        with when("利用チームが検索して申請し、提供チームが承認する"):
            if not tokens:
                consumer.get_by_role("button", name="利用チーム", exact=True).click()
            navigate(consumer, "APIカタログ")
            consumer.locator("summary").filter(has_text="検索条件").click()
            consumer.get_by_label("キーワードで検索").fill("在庫一覧を取得")
            consumer.get_by_role("button", name="検索", exact=True).click()
            expect(consumer.get_by_role("link", name="棚卸API")).to_be_visible()
            capture(consumer, "02-search", "OpenAPIの操作名「在庫一覧を取得」で見つかったAPI")
            consumer.get_by_role("link", name="棚卸API").click()
            consumer.get_by_role("link", name="利用申請へ進む").click()
            consumer.get_by_label("利用目的").fill("月末の棚卸し")
            submit_application(consumer)
            expect(
                consumer.get_by_role("row")
                .filter(has_text="finance · 検証")
                .get_by_text("承認待ち", exact=True)
            ).to_be_visible()
            capture(consumer, "03-pending", "利用チームの申請が検証環境で承認待ちになった状態")
            navigate(provider, "届いた申請")
            provider.get_by_label("承認・却下理由").fill("対象の倉庫を記載してください")
            provider.once(
                "dialog",
                lambda dialog: (
                    dialog.accept(dialog.default_value) if dialog.type == "prompt" else dialog.accept()
                ),
            )
            provider.get_by_role("button", name="却下", exact=True).click()
            expect(provider.get_by_text("finance · 検証 · 却下")).to_be_visible()
            capture(provider, "04-rejected", "提供者が最初の申請を却下した結果")
            navigate(consumer, "自分の申請")
            expect(consumer.get_by_text("判断理由　対象の倉庫を記載してください")).to_be_visible()
            expect(consumer.get_by_role("button", name="APIを開く")).to_have_count(0)
            capture(consumer, "04b-reason", "利用者が却下理由を読み、再申請前に確認できる")

            navigate(consumer, "APIカタログ")
            consumer.get_by_role("link", name="棚卸API").click()
            consumer.get_by_role("link", name="finance・共有・検証の内容を修正して再申請").click()
            expect(consumer.get_by_label("利用目的")).to_have_value("月末の棚卸し")
            consumer.get_by_label("利用プロジェクト").select_option("finance")
            consumer.locator("#environment").select_option("sandbox")
            consumer.get_by_label("利用目的").fill("岐阜倉庫の月末棚卸し")
            submit_application(consumer)
            expect(
                consumer.get_by_role("row")
                .filter(has_text="finance · 検証")
                .get_by_text("承認待ち", exact=True)
            ).to_be_visible()
            navigate(provider, "届いた申請")
            provider.get_by_label("承認・却下理由").fill("用途を確認")
            provider.once("dialog", lambda dialog: dialog.accept())
            provider.get_by_role("button", name="承認", exact=True).click()
            expect(provider.get_by_role("button", name="権限を取り消す")).to_be_visible()
            capture(provider, "05-approved", "利用目的を追記した再申請に権限が付与された状態")
        with then("利用チームはスマートフォン幅でAPIを呼べる"):
            navigate(consumer, "自分の申請")
            guide_page(consumer.get_by_role("button", name="APIを開く"), "status-3", "invoke-1")
            consumer.get_by_role("button", name="APIを開く").click()
            expect(consumer.get_by_role("heading", name="API仕様")).to_be_visible()
            item = consumer.locator(".doc-operation").filter(
                has=consumer.locator("summary", has_text="GET /items/{sku}")
            )
            item.locator("summary").first.click()
            guide_page(item.locator("summary").first, "invoke-2")
            run = item.get_by_role("button", name="短期認証で呼び出す")
            guide_page(run, "invoke-5")
            run.click()
            expect(item.get_by_text("sku を入力してください")).to_be_visible()
            guide_page(item.get_by_label("sku（path）"), "invoke-3")
            item.get_by_label("sku（path）").fill("TS-01")
            with consumer.expect_response(
                lambda r: r.url.endswith("/invoke/stock-lookup/sandbox/finance/items/TS-01")
            ) as invoked:
                run.click()
            assert invoked.value.status == 200
            output = item.locator("pre[aria-live]").filter(has_text="HTTP 200")
            expect(output).to_contain_text("TS-01")
            video_detail("trial-result", output)
            expect(item.locator("pre").filter(has_text="curl")).to_contain_text(
                "/invoke/stock-lookup/sandbox/finance/items/TS-01"
            )
            capture(
                output,
                "06-invoked",
                "SKUを指定し、API仕様内で短期認証を発行して得たHTTPステータスと応答本文",
            )
            contrast = output.evaluate(r"""element => {
                const style = getComputedStyle(element);
                function luminance(rgb) {
                    const [r,g,b] = rgb.match(/\d+/g).slice(0,3).map(channel => {
                        const v = Number(channel) / 255;
                        return v <= 0.04045 ? v/12.92 : ((v+0.055)/1.055)**2.4;
                    });
                    return 0.2126*r + 0.7152*g + 0.0722*b;
                }
                const a = luminance(style.color), b = luminance(style.backgroundColor);
                return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
            }""")
            assert contrast >= 4.5
            assert consumer.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with when("掲載を取り下げると新規申請が止まり、承認済みの利用は続く"):
            consumer.get_by_role("link", name="別の環境・申請対象を選ぶ").click()
            expect(consumer.get_by_role("button", name="申請する", exact=True)).to_be_hidden()
            navigate(provider, "提供するAPI")
            provider.get_by_role("link", name="棚卸API").click()
            provider.once(
                "dialog",
                lambda dialog: (
                    dialog.accept(dialog.default_value) if dialog.type == "prompt" else dialog.accept()
                ),
            )
            provider.get_by_role("button", name="掲載を取り下げる").click()
            expect(provider.get_by_role("button", name="公開申請する")).to_be_visible()
            consumer.locator("#environment").select_option("production")
            consumer.get_by_label("利用目的").fill("本番の在庫照会")
            consumer.get_by_role("button", name="申請する").click()
            expect(consumer.get_by_role("alert")).to_have_text("対象のAPIまたは環境は申請できません")
            capture(
                consumer.get_by_role("alert"), "07-unlisted", "掲載取り下げ後の新規申請に対する拒否理由"
            )
            navigate(consumer, "APIカタログ")
            expect(consumer.get_by_text("該当するAPIはありません。")).to_be_visible()
            navigate(consumer, "自分の申請")
            consumer.get_by_role("button", name="APIを開く").click()
            expect(consumer.get_by_role("button", name="申請する")).to_have_count(0)
            # 認証情報がある商品を開き直すと操作は閉じているため、同じ操作を明示的に開く。
            summary = item.locator("summary").first
            expect(summary).to_be_visible()
            if item.get_attribute("open") is None:
                summary.click()
            item.get_by_label("sku（path）").fill("TS-01")
            stock_url = url + "/api/invoke/stock-lookup/sandbox/finance/items/TS-01"
            continued, continued_trace = invoke_existing_stock(consumer, item, stock_url, 200)
            expect(continued).to_contain_text("TS-01")
        with when("提供者が権限を取り消す"):
            navigate(provider, "利用権限の管理")
            grants = provider.get_by_role("table", name="利用権限の管理")
            grant_row = grants.get_by_role("row").filter(has_text="棚卸API")
            choice = grant_row.get_by_role("button", name="棚卸API", exact=True)
            choice.click()
            expect(choice).to_have_attribute("aria-pressed", "true")
            grant = provider.get_by_role("region", name="棚卸API", exact=True)
            expect(grant.get_by_text("検証", exact=True)).to_be_visible()
            capture(provider, "07b-managed-grants", "提供商品に対する利用権限の一覧と取消対象")
            grant.get_by_label("取消理由").fill("棚卸し完了")
            provider.once(
                "dialog",
                lambda dialog: (
                    dialog.accept(dialog.default_value) if dialog.type == "prompt" else dialog.accept()
                ),
            )
            grant.get_by_role("button", name="権限を取り消す", exact=True).click()
            expect(grant_row).to_have_count(0)
        with then("同じ利用画面からの再実行を拒否し、業務操作履歴に記録する"):
            rejected, rejected_trace = invoke_existing_stock(consumer, item, stock_url, 403)
            assert rejected_trace != continued_trace
            capture(rejected, "08-revoked", "権限を取り消した後、同じ利用者の呼び出しを拒否")
            item.get_by_role("button", name="この実行の業務操作履歴", exact=True).click()
            row = consumer.locator(".result-table tbody tr")
            expect(row).to_have_count(1)
            expect(row).to_contain_text("呼び出し拒否")
            expect(row).to_contain_text(rejected_trace)
            capture(consumer, "08b-trace", "取消後の403からリクエストIDで特定した監査記録")
            navigate(provider, "業務操作履歴")
            expect(
                provider.get_by_role("row")
                .filter(has_text="invoke.denied")
                .filter(has_text=consumer_subject)
            ).to_have_count(0)
            expect(
                provider.get_by_role("row")
                .filter(has=provider.get_by_text("apply", exact=True))
                .filter(has_text=consumer_subject)
                .first
            ).to_be_visible()
            capture(provider, "09-audit", "利用者・操作・リクエストIDを表示した業務操作履歴")
            assert remote_requests == []
        browser.close()
