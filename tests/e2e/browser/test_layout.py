"""6種類の権限で全メニューを開き、狭幅と広幅で余白・操作領域・横あふれを検査する。"""

import os
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_screen, measure_home


def assert_button_markers(page: Page) -> None:
    """ボタンの文言、内側の装飾、ブラウザーが描画するリストマーカーを検査する。"""
    buttons = page.locator(
        'button, input:is([type="button"], [type="submit"], [type="reset"]), '
        '[role="button"], .btn, .list-disclosure > summary'
    )
    violations = buttons.evaluate_all("""buttons => {
        const triangle = /[▼▽▾▿⏷🔻🔽⌄⌵]/u;
        return buttons.flatMap(button => {
            const label = button.innerText || button.value || button.getAttribute('aria-label') || '';
            const elements = [button, ...button.querySelectorAll('*')];
            for (const el of elements) {
                for (const pseudo of ['::before', '::after', '::marker']) {
                    const content = getComputedStyle(el, pseudo).content;
                    if (triangle.test(content)) return [label + ' ' + pseudo + ' ' + content];
                }
                const style = getComputedStyle(el);
                if (style.display.includes('list-item') &&
                    ['disclosure-open', 'disclosure-closed'].includes(style.listStyleType)) {
                    return [label + ' ' + style.listStyleType];
                }
            }
            return triangle.test(label) ? [label] : [];
        });
    }""")
    assert not violations, (page.url, violations)


def assert_action_spacing(page: Page, *, account: bool = False) -> None:
    """各操作のクリック領域の間隔を、折り返しや入れ子の配置も含めて実測する。"""
    root = page.locator(".personal-menu") if account else page
    actions = root.locator(
        """button, a[href], input, select, textarea, summary, [role="button"], [role="link"], label,
        .content .resource-table, .content .table-scroll, .content table"""
    )
    violations = actions.evaluate_all("""elements => {
        const tableBox = el => el.matches('.resource-table, .table-scroll, table');
        const controls = elements.filter(el => el.checkVisibility({visibilityProperty: true}) &&
            !(el.matches('table') && el.parentElement.closest('.resource-table, .table-scroll')));
        const label = el => el.getAttribute('aria-label') || el.textContent.trim().slice(0, 24) || el.id;
        const boxes = controls.flatMap(el => [...el.getClientRects()]
            .filter(r => r.width && r.height).map(r => ({el, r}))).sort((a, b) => a.r.top - b.r.top);
        const violations = [];
        for (const [i, a] of boxes.entries()) {
            for (let j = i + 1; j < boxes.length; j++) {
                const b = boxes[j];
                const dy = b.r.top - a.r.bottom;
                if (dy >= 16) break;
                if (a.el.contains(b.el) || b.el.contains(a.el) ||
                    a.el.control === b.el || b.el.control === a.el) continue;
                const dx = Math.max(a.r.left - b.r.right, b.r.left - a.r.right);
                const gap = Math.max(dx, dy);
                const table = tableBox(a.el) || tableBox(b.el);
                if (table && (!a.el.closest('.content') || !b.el.closest('.content'))) continue;
                let minimum = table ? 8 : 4;
                if (a.el.matches('.btn') && b.el.matches('.btn')) minimum = 16;
                if (a.el.parentElement === b.el.parentElement) {
                    if (a.el.parentElement.matches('.time-chart')) minimum = 0;
                    if (a.el.parentElement.matches('.calendar-days')) minimum = 2;
                }
                if (gap < minimum - 0.01) {
                    violations.push([label(a.el), label(b.el), gap, minimum]);
                }
            }
        }
        return violations;
    }""")
    assert not violations, (page.url, page.viewport_size, violations)


def assert_header_row(page: Page) -> None:
    """現在地、表示中のリンク、メニューボタンが同じ一行に収まることを確認する。"""
    bounds = page.locator(".console-tools").evaluate("""bar => {
        const rects = [...bar.querySelectorAll('button, a, .crumb strong, .crumb span')]
            .filter(el => el.getClientRects().length)
            .flatMap(el => {
                const range = document.createRange();
                range.selectNodeContents(el);
                return [...range.getClientRects()];
            }).filter(rect => rect.height && rect.width);
        return [Math.max(...rects.map(r => r.top)), Math.min(...rects.map(r => r.bottom))];
    }""")
    assert bounds[0] < bounds[1], f"[location-stays-on-one-row] {page.url} {page.viewport_size} {bounds}"


def test_project_header_scroll(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """プロジェクト詳細の現在地を保ち、狭幅・広幅の左ナビだけから組織・管理の末尾へ移動する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "shell.db")}
    project = "#/projects/detail/finance"
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH") or None,
            args=["--no-zygote", "--disable-gpu", "--disable-software-rasterizer"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url + "/" + project)
        page.get_by_role("button", name="管理者", exact=True).click(timeout=30000)
        mast = page.locator("header.mast")
        crumb = mast.locator(".crumb")
        title = page.locator(".content h1")
        nav = page.get_by_role("navigation", name="ポータル", exact=True)
        toggle = mast.get_by_role("button", name="ナビゲーション", exact=True)
        expect(title).to_have_text("プロジェクトの詳細", timeout=30000)
        expect(crumb.get_by_role("link", name="プロジェクト")).to_have_attribute("href", "#/projects")
        expect(crumb.locator('[aria-current="page"]')).to_have_text("プロジェクトの詳細")
        expect(mast.locator("nav")).to_have_count(0)
        expect(mast.get_by_label("画面・API・マニュアルを検索")).to_be_visible()
        expect(mast.get_by_label("表示モード")).to_be_visible()
        expect(mast.get_by_label("個人メニュー")).to_be_visible()
        expect(mast.get_by_role("button", name="通知を開く", exact=False)).to_be_visible()
        rail_width = nav.evaluate("el => el.getBoundingClientRect().width")
        header_height = mast.evaluate("el => el.getBoundingClientRect().height")
        inset = page.locator(".content").evaluate(
            "el => parseFloat(getComputedStyle(el).paddingInlineStart)"
        )
        assert (rail_width, header_height, inset) == (212, 68, 36)
        capture_image(
            request.node,
            "layout",
            page,
            "project-header-desktop",
            "1440px幅で現在地・横断検索・表示モード・通知・本人の操作を同じヘッダーに表示",
        )
        expect(
            nav.locator(".rail-quick").get_by_role("link", name="プロジェクト", exact=True)
        ).to_have_attribute("aria-current", "location")
        mast.get_by_label("個人メニュー", exact=True).press("Enter")
        expect(mast.get_by_role("button", name="ログアウト")).to_be_visible()
        page.keyboard.press("Control+k")
        expect(mast.locator("#global-query"), "[header-search-shortcut]").to_be_focused()
        expect(mast.get_by_role("button", name="ログアウト")).to_be_hidden()
        nav.get_by_text("すべてのメニュー", exact=True).click()
        group = nav.get_by_role("link", name="組織・管理")
        last = nav.locator(".rail-links a").last
        expect(group).to_have_attribute("aria-expanded", "true")
        destination = last.get_attribute("href")
        assert destination == "#/audit-logs"
        for width in (320, 390, 768, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            assert_header_row(page)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        # PCで別の分類を開いた後もフォーカスを保ち、子項目を上から順に選べる。
        discover = nav.get_by_role("link", name="APIを探す", exact=True)
        discover.press("Enter")
        expect(discover).to_have_attribute("aria-expanded", "true")
        expect(title).to_have_text("APIカタログ")
        expect(discover).to_be_focused()
        page.keyboard.press("Tab")
        expect(nav.locator(".rail-links a").first).to_be_focused()
        page.go_back()
        expect(title).to_have_text("プロジェクトの詳細")
        group.focus()
        for link in nav.locator(".rail-links a").all():
            page.keyboard.press("Tab")
            expect(link).to_be_focused()
            expect(link).to_be_in_viewport()
        last.press("Enter")
        expect(page).to_have_url(url + "/" + destination)
        expect(title).to_have_text("監査履歴")
        expect(title).to_be_focused()
        page.go_back()
        expect(title).to_have_text("プロジェクトの詳細")
        page.set_viewport_size({"width": 390, "height": 844})
        expect(toggle).to_have_attribute("aria-expanded", "false")
        expect(mast.locator(".brand-mark")).to_be_visible()
        toggle.press("Enter")
        expect(nav).to_be_visible()
        group.focus()
        group.press("Escape")
        assert toggle.get_attribute("aria-expanded") == "false", "[escape-closes-navigation]"
        expect(toggle).to_be_focused()
        expect(nav).to_be_hidden()
        expect(page).to_have_url(url + "/" + project)
        toggle.press("Enter")
        assert crumb.locator('[aria-current="page"]').evaluate("el => el.scrollWidth <= el.clientWidth")
        capture_image(
            request.node,
            "layout",
            page,
            "project-header-scroll",
            "390px幅で現在地と組織・管理の子項目を別の場所に表示",
        )
        last.press("Enter")
        expect(title).to_have_text("監査履歴")
        expect(title).to_be_focused()
        expect(toggle).to_have_attribute("aria-expanded", "false")
        toggle.press("Enter")
        page.go_back()
        expect(title).to_have_text("プロジェクトの詳細")
        expect(crumb.locator('[aria-current="page"]')).to_have_text("プロジェクトの詳細")
        expect(toggle).to_have_attribute("aria-expanded", "false")
        page.goto(url + "/#/exists-nowhere")
        expect(title).to_have_text("画面が見つかりません")
        expect(crumb.locator('[aria-current="page"]')).to_have_text("画面が見つかりません")
        crumb.get_by_role("link", name="ホーム").press("Enter")
        expect(title).to_have_text("ホーム")
        expect(crumb).to_have_text("ホーム")
        page.reload()
        expect(title).to_have_text("ホーム", timeout=30000)
        expect(crumb).to_have_text("ホーム")
        personal = mast.get_by_label("個人メニュー")
        personal.press("Enter")
        profile = mast.get_by_role("link", name="自分のプロフィール")
        expect(profile).to_be_visible()
        expect(mast.get_by_role("button", name="ログアウト")).to_be_visible()
        assert_action_spacing(page, account=True)
        profile.press("Escape")
        expect(profile).to_be_hidden()
        expect(personal).to_be_focused()
        search = mast.get_by_label("画面・API・マニュアルを検索")
        search.focus()
        assert search.evaluate("el => el.getBoundingClientRect().width >= innerWidth * 0.9")
        search.press("Tab")
        navigate(page, "使い方ガイド")
        expect(title).to_have_text("使い方ガイド")
        page.set_viewport_size({"width": 320, "height": 900})
        article = "APIを探して利用を申請する"
        page.locator("#guide-grid").get_by_role("link", name=article, exact=True).press("Enter")
        expect(title).to_have_text(article)
        page.locator("details").evaluate_all("nodes => nodes.forEach(node => node.open = true)")
        assert_header_row(page)
        scroll_width, viewport = page.evaluate(
            "() => [document.documentElement.scrollWidth, innerWidth]"
        )
        assert scroll_width <= viewport, (
            f"[long-location-fits-narrow-header] {scroll_width} > {viewport}"
        )
        guide = crumb.get_by_role("link", name="使い方ガイド", exact=True)
        expect(guide).to_have_attribute("href", "#/guide")
        expect(crumb.locator('[aria-current="page"]')).to_have_text(article)
        guide.press("Enter")
        expect(title).to_have_text("使い方ガイド")
        browser.close()


def assert_layout(page: Page) -> None:
    """展開後のページ幅、関連する欄の間隔、表見出しとグラフの実寸を確認する。"""
    page.evaluate("document.fonts.ready")
    page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    heading = page.locator(".content > .page-heading")
    expect(heading.locator("h1")).to_have_count(1)
    expect(page.locator(".content h1")).to_have_count(1)
    if not page.locator(".content > .notice").count():
        page.wait_for_function(
            """() => {
            const el = document.querySelector('.content > :is(.list-return, .page-heading):first-child');
            if (!el || !el.getClientRects().length) return false;
            const inset = el.getBoundingClientRect().top - el.parentElement.getBoundingClientRect().top;
            return inset === (innerWidth <= 780 ? 16 : 24);
        }""",
            timeout=5000,
        )
    assert_header_row(page)
    assert_button_markers(page)
    assert_action_spacing(page)
    # 本文に重なる個人メニューの中は開いた状態で別に測る。
    page.locator("details:not(.personal-menu)").evaluate_all(
        "nodes => nodes.forEach(node => node.open = true)"
    )
    assert_button_markers(page)
    assert_action_spacing(page)
    account = page.locator(".personal-menu")
    if account.count():
        account.evaluate("menu => menu.open = true")
        assert_action_spacing(page, account=True)
        account.evaluate("menu => menu.open = false")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for bar in page.locator(".time-bar").evaluate_all(
        "els => els.map(el => [el.getBoundingClientRect().width, el.getBoundingClientRect().height])"
    ):
        assert min(bar) >= 24, bar
    # 日本語と英数字で代替フォントが異なっても、同じ行の文字は縦方向に重なる。
    headings = page.locator(".crumb a:visible, .resource-table thead th:visible")
    for heading in headings.all():
        assert heading.evaluate("""el => {
            const range = document.createRange();
            range.selectNodeContents(el);
            const rects = [...range.getClientRects()];
            return rects.length && Math.max(...rects.map(r => r.top)) < Math.min(...rects.map(r => r.bottom));
        }""")
    fields = page.locator(".filter-grid > .field:visible")
    if fields.count() > 1 and page.viewport_size["width"] == 320:
        gap = fields.first.evaluate("""el => {
            const next = el.parentElement.querySelectorAll('.field')[1];
            return next.getBoundingClientRect().top - el.getBoundingClientRect().bottom;
        }""")
        assert 16 <= gap <= 24, gap
    if page.viewport_size["width"] == 320:
        guide = page.locator(".guide-search")
        if guide.count():
            assert (
                guide.locator(".field")
                .nth(1)
                .evaluate(
                    "el => el.getBoundingClientRect().width === el.parentElement.querySelector('.field').getBoundingClientRect().width"
                )
            )
        composer = page.locator(".chat-composer")
        if composer.count():
            assert composer.locator(".field").first.evaluate(
                "el => el.getBoundingClientRect().width >= el.parentElement.clientWidth - 1"
            )


def inspect_screen(page: Page, case: pytest.Item, role: str, label: str) -> None:
    details = page.locator("details")
    initial = details.evaluate_all("nodes => nodes.map(node => node.open)")
    for width in (320, 768, 1440):
        details.evaluate_all(
            "(nodes, initial) => nodes.forEach((node, i) => node.open = initial[i])", initial
        )
        page.set_viewport_size({"width": width, "height": 900})
        try:
            if role == "consumer" and label == "APIキー":
                expect(
                    page.get_by_role("table", name="APIキー一覧").get_by_text("余白検証用", exact=True)
                ).to_be_visible()
            if width in (320, 1440):
                capture_screen(case, page, role, "表示", label)
            assert_layout(page)
            if role == "consumer" and label == "APIキー":
                capture_image(
                    case, "layout", page, f"api-key-table-{width}", f"APIキー一覧・画面幅{width}px"
                )
            if role == "consumer" and label == "自分の申請":
                row = (
                    page.get_by_role("row")
                    .filter(has=page.get_by_role("button", name="APIを開く", exact=True))
                    .first
                )
                expect(row.get_by_role("button", name="APIクライアントで開く")).to_be_visible()
                capture_image(
                    case, "layout", row, f"request-actions-{width}", f"承認済みの申請・画面幅{width}px"
                )
        except AssertionError:
            capture_image(case, "layout", page, f"{role}-{label}-{width}", label)
            raise


def inspect_details(page: Page, label: str, case: pytest.Item, role: str) -> None:
    # 一覧から実際に開ける項目を使い、商品・組織の詳細と全ガイドの画面例も確認する。
    if label == "使い方ガイド":
        selector = "#guide-grid a"
    elif label == "APIカタログ":
        selector = ".asset-title"
    elif label in {"部署", "プロジェクト"}:
        selector = '.resource-table a[href*="/detail/"]'
    else:
        return
    entries = page.locator(selector).evaluate_all(
        "els => els.map(el => [el.getAttribute('href'), el.textContent])"
    )
    if label == "使い方ガイド":
        assert entries, label
    else:
        entries = entries[:1]
    for path, name in entries:
        page.locator(selector).and_(page.locator(f'a[href="{path}"]')).first.click()
        expected = label + "の詳細" if label in {"部署", "プロジェクト"} else name
        expect(page.locator(".content h1")).to_have_text(expected)
        expect(page.locator(".notice.error")).to_have_count(0)
        inspect_screen(page, case, role, path.replace("/", "-").lstrip("#-"))
        back = page.locator(".content > a:first-child").filter(
            has_text={"部署": "部署一覧", "プロジェクト": "プロジェクト一覧"}.get(label, label)
            + "へ戻る"
        )
        expect(back).to_have_css("text-decoration-line", "underline")
        back.press("Enter")
        expect(page.locator(selector).first).to_be_visible()


def test_role_screen_layout(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """6種類の権限で全メニューを開き、狭幅と広幅で余白・操作領域・横あふれを検査する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "layout.db")}
    with serve_portal(env) as url, httpx.Client(base_url=url + "/api/", trust_env=False) as api:
        seed(api, 1)
        admin = {
            "Authorization": "Bearer " + api.post("demo/admin").raise_for_status().json()["access_token"]
        }
        api.put(
            "workspace/units/planning", headers=admin, json={"kind": "department", "name": "業務企画部"}
        ).raise_for_status()
        with httpx.Client(base_url=url, trust_env=False) as portal:
            approved(portal, headers(portal, "provider"), headers(portal, "consumer"))
        consumer = {
            "Authorization": "Bearer "
            + api.post("demo/consumer").raise_for_status().json()["access_token"]
        }
        api.post(
            "credentials",
            headers=consumer,
            json={
                "name": "余白検証用",
                "mode": "bearer",
                "kind": "personal",
                "project": "finance",
            },
        ).raise_for_status()
        api.post(
            "keys",
            headers=consumer,
            json={"name": "旧方式の余白検証用", "kind": "personal", "project": "finance"},
        ).raise_for_status()
        roles = ["consumer", "provider", "admin", "auditor"]
        for unit in ("planning", "finance"):
            email = unit + "@example.org"
            member = (
                api.post(
                    "members",
                    headers=admin,
                    json={
                        "full_name": "試験 花子",
                        "email": email,
                        "role": "consumer",
                        "project": "finance",
                    },
                )
                .raise_for_status()
                .json()
            )
            api.put(
                "workspace/memberships",
                headers=admin,
                json={"subject": member["subject"], "unit_id": unit, "leader": True},
            ).raise_for_status()
            roles.append(email)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
            for role in roles:
                page = browser.new_page(viewport={"width": 1440, "height": 900})
                token = api.post("demo/" + role).raise_for_status().json()["access_token"]
                page.goto(url)
                expect(page.get_by_role("button", name="利用チーム", exact=True)).to_be_visible(
                    timeout=30000
                )
                assert_button_markers(page)
                assert_action_spacing(page)
                page.evaluate("token => sessionStorage.setItem('access', token)", token)
                page.reload()
                nav = page.get_by_role("navigation", name="ポータル")
                expect(nav).to_be_visible(timeout=30000)
                measure_home(request.node, page, role)
                nav.get_by_text("すべてのメニュー", exact=True).click()
                purposes = nav.locator(".nav-item").all_text_contents()
                assert len(purposes) == 5
                expect(page.locator(".mast nav")).to_have_count(0)
                labels = []
                for purpose in purposes:
                    group = nav.get_by_role("link", name=purpose, exact=True)
                    if group.get_attribute("aria-expanded") != "true":
                        with page.expect_response(lambda response: response.url.endswith("/me")):
                            group.click()
                    expect(nav.locator('[aria-expanded="true"]')).to_have_text(purpose)
                    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
                    children = nav.locator(".rail-links a")
                    assert children.count(), purpose
                    labels.extend(children.all_text_contents())
                assert len(labels) == len(set(labels)) and len(labels) >= 15, (role, labels)
                for label in labels:
                    navigate(page, label)
                    expect(nav.locator('.rail-links [aria-current="page"]')).to_have_text(label)
                    expect(page.locator(".notice.error")).to_have_count(0)
                    inspect_screen(page, request.node, role, label)
                    if role == "consumer" and label == "アクセスログ":
                        capture_image(
                            request.node, "layout", page, "log-buttons", "三角を表示しない操作ボタン"
                        )
                    inspect_details(page, label, request.node, role)
                page.close()
            browser.close()


def test_table_action_clearance(request: pytest.FixtureRequest) -> None:
    """表内の操作を許容し、表の前後に置いた操作が境界に近すぎる場合と重なる場合を検知する。"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.set_content("""<main class="content"><button>前</button>
            <section class="resource-table"><table><tr><td><button>行内</button></td></tr></table></section>
            <details><summary>後</summary></details></main>""")
        css = (
            Path(__file__).resolve().parents[3]
            / "packages/frontend/src/web_app/components/list_layout.css"
        )
        page.add_style_tag(path=css)
        assert_action_spacing(page)
        capture_image(
            request.node,
            "layout",
            page.locator("main"),
            "table-clearance",
            "表の前後に8pxの余白を設けた境界検証用の画面",
        )
        for before, after in ((7, 8), (8, -4)):
            page.locator("section").evaluate(
                "(el, m) => el.style.marginBlock = m", f"{before}px {after}px"
            )
            with pytest.raises(AssertionError, match="前|後"):
                assert_action_spacing(page)
        browser.close()
