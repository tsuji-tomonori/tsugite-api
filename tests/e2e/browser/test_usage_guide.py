"""役割と検索語で使い方を絞り込み、記事から対象画面を開く操作と読み取り専用の部品プレビューを検証する。"""

import json
import os
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, BrowserContext, Locator, expect, sync_playwright

from packages.frontend.src.web_app.content.guide_content import BY_ID, GUIDES, QUICK_STARTS, Guide
from packages.frontend.src.web_app.content.guide_features import FEATURES
from packages.frontend.src.web_app.content.guide_workflows import WORKFLOWS
from tests.architecture.frontend.test_guide_coverage import check_pages
from tests.support.catalog_journey import navigate
from tests.support.guide_page_modes import write_mode_variants
from tests.support.guide_pages import guide_page
from tests.support.portal_server import ROOT, serve_portal
from tests.support.screenshots import capture_image, source_sha


def guide_targets(preview: Locator, targets: tuple[str, ...]) -> Iterator[Locator]:
    """各操作名に対応する全行を返す。幅で切り替える入力欄は一方だけを表示する。"""
    for target in targets:
        controls = preview.locator(f'[data-guide-target="{target}"]:visible')
        if target.startswith("#"):
            expect(controls).to_have_count(1)
        else:
            expect(controls).not_to_have_count(0)
        yield from controls.all()


def test_usage_guide(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """役割と検索語で使い方を絞り込み、手順から対象画面を開ける"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "guide.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        tasks = (
            ("利用チーム", "利用者", "夜間バッチから呼びたい", "credential", "APIキー"),
            ("提供チーム", "提供者", "読み取りだけ許可したい", "operations", "提供するAPI"),
            ("管理者", "管理者", "新入社員を招待したい", "member", "ユーザー管理"),
        )
        for persona, role, query, article, target in tasks:
            page = browser.new_page(viewport={"width": 390 if role == "利用者" else 1200, "height": 850})
            page.goto(url)
            with page.expect_response(url + "/api/me") as me:
                page.get_by_role("button", name=persona, exact=True).click()
            navigate(page, "使い方ガイド")
            if role == "利用者":
                flows = page.locator(".guide-workflows")
                flows.get_by_text("業務の流れを役割別に確認する", exact=True).press("Enter")
                expect(flows.locator("section details")).to_have_count(20)
                flows.get_by_text("倉庫在庫の検索・申請と承認状況", exact=True).press("Enter")
                example = flows.locator("#workflow-apply-3").get_by_role("link")
                expect(example).to_have_attribute("href", "/guide-pages/apply-3.html#guide-target")
                expect(example).to_have_attribute("rel", "noopener")
                page.get_by_label("表示モード", exact=True).select_option("dark")
                expect(example).to_have_attribute("href", "/guide-pages/apply-3-dark.html#guide-target")
                page.get_by_label("表示モード", exact=True).select_option("auto")
                expect(example).to_have_attribute("href", "/guide-pages/apply-3.html#guide-target")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.get_by_text("画面別の操作先", exact=True).click()
            items = page.locator("#guide-screen-index > li")
            allowed = sorted(me.value.json()["allowed_screens"])
            expect(items).to_have_count(len(allowed))
            assert items.evaluate_all("rows => rows.map(row => row.dataset.guideRoute)") == allowed
            entry = items.locator('a[href="#/catalog"]').first
            entry.click()
            expect(page).to_have_url(url + "/#/catalog")
            navigate(page, "使い方ガイド")
            start = page.locator(".guide-start")
            tab = start.get_by_role("button", name=role, exact=True)
            tab.press("Enter")
            expect(tab).to_have_attribute("aria-pressed", "true")
            expect(start.get_by_role("heading", name=role + "向けガイド")).to_be_visible()
            goal, path = QUICK_STARTS[role]
            for key in path:
                topic = start.locator(f"#lesson-{key}-button")
                topic.press("Enter")
                expect(topic).to_have_attribute("aria-pressed", "true")
                panel = start.locator(f"#lesson-{key}")
                expect(start.get_by_role("article")).to_have_count(1)
                expect(panel).to_be_visible()
                expect(panel.locator(".guide-preview")).to_have_js_property("inert", True)
                expect(panel.locator("[data-guide-target]").first).to_be_visible()
                expect(panel.get_by_role("link", name=BY_ID[key].title, exact=True)).to_have_attribute(
                    "href", "#/guide/" + key
                )
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            first_key = next(iter(path))
            start.locator(f"#lesson-{first_key}-button").click()
            start.get_by_role("link", name=BY_ID[first_key].title, exact=True).click()
            for number, key in enumerate(path, 1):
                expect(page).to_have_url(url + "/#/guide/" + key)
                expect(
                    page.get_by_text(
                        f"{role}のクイックスタート　{number}/{len(path)}　{goal}", exact=True
                    )
                ).to_be_visible()
                if number < len(path):
                    page.get_by_role("link", name="次の手順へ", exact=False).click()
            expect(page.get_by_text(f"{role}のクイックスタートはここまでです。")).to_be_visible()
            page.get_by_role("link", name="使い方ガイドへ戻る").click()
            page.locator("summary").filter(has_text="検索条件").click()
            user_input = page.get_by_role("searchbox", name="何をしたいですか？")
            user_input.fill(query)
            page.get_by_label("業務の種類", exact=True).select_option(role)
            first = page.locator("#guide-grid tr:visible a").first
            expect(first).to_have_attribute("href", "#/guide/" + article)
            first.click()
            preview = page.locator(".guide-preview")
            steps = page.locator(".guide-article > ol > li")
            expect(steps.first).to_be_visible()
            assert steps.count() > 1 and steps.count() == preview.count()
            for step, instruction in zip(steps.all(), BY_ID[article].walkthrough, strict=True):
                sample = step.locator("figure .guide-preview")
                assert sample.evaluate("el => el.inert")
                for marker in guide_targets(sample, instruction.targets):
                    expect(marker).to_be_visible()
                    expect(marker).to_have_css("outline-style", "solid")
                    expect(marker).to_have_css("outline-color", "rgb(214, 50, 50)")
            control = preview.locator("input:not([type=hidden]), select").first
            control.evaluate("el => el.focus()")
            expect(control).not_to_be_focused()
            if role == "管理者":
                email = preview.locator("[data-guide-target='#member-email']")
                email.click(force=True)
                page.keyboard.type("sample")
                expect(email).to_have_value("")
                pressed = preview.locator("button").first
                pressed.evaluate("el => el.addEventListener('click', () => el.dataset.clicked = 'yes')")
                pressed.click(force=True)
                expect(pressed).not_to_have_attribute("data-clicked", "yes")
                theme = page.get_by_role("combobox", name="表示モード")
                theme.select_option("light")
                light = email.evaluate("el => getComputedStyle(el).backgroundColor")
                theme.select_option("dark")
                assert email.evaluate("el => getComputedStyle(el).backgroundColor") != light
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            capture_image(request.node, "guide", page, article, role + "が検索して開いた手順")
            page.go_back()
            filters = page.locator("details").filter(has=page.locator("#guide-query"))
            expect(filters, "[guide-resume-filters]").to_have_js_property("open", True)
            expect(user_input).to_have_value(query)
            expect(page.get_by_label("業務の種類", exact=True)).to_have_value(role)
            expect(first, "[guide-resume-row]").to_be_focused()
            user_input.fill("unmatchedXYZ")
            expect(page.locator("#guide-empty")).to_be_visible()
            page.get_by_role("button", name="条件をクリア").click()
            expect(user_input).to_be_focused()
            cards = page.locator("#guide-grid tr:visible a")
            expect(cards).to_have_count(len(GUIDES))
            if role == "利用者":
                page.locator('#guide-grid [href="#/guide/member"]').click()
                expect(page.get_by_role("button", name="「ユーザー管理」を開く")).to_have_count(0)
                page.get_by_role("link", name="使い方ガイドへ戻る").click()
            page.locator(f'#guide-grid [href="#/guide/{article}"]').click()
            page.get_by_role("button", name=f"「{target}」を開く").click()
            expect(page.get_by_role("heading", name=target, exact=True).first).to_be_visible()
            page.close()
        browser.close()


@pytest.fixture(scope="module")
def guide_portal(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, Browser, bool]]:
    """集約済みの全手順が指定された場合は、同じ配信元のポータルに実物を設置する。"""
    work = tmp_path_factory.mktemp("manual")
    database = work / "guide.db"
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{database}"}
    dist = Path(env.get("FRONTEND_DIST", ROOT / "packages/frontend/dist"))
    verified = env.get("TSUGITE_VERIFIED_GUIDE_PAGES")
    installed = dist / "guide-pages"
    # 個別のCI分割には全HTMLがなく、既存の集約後の検査が全手順を照合する。
    if verified or installed.is_dir():
        source = Path(verified) if verified else installed
        check_pages(source)
        if verified:
            site = work / "site"
            shutil.copytree(dist, site, ignore=shutil.ignore_patterns("guide-pages"))
            shutil.copytree(source, site / "guide-pages")
            env["FRONTEND_DIST"] = str(site)
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        yield url, browser, bool(verified) or installed.is_dir()
        browser.close()


CHOICE_STEPS = {
    "credential-2": ("credential-2", "app-key", "system"),
    "apply-4": ("apply-4", "apply-team"),
}


def check_responsive_choices(region: Locator, identity: str) -> None:
    """申請対象と認証方式を画面幅ごとに記事・動画と照合し、タブと選択欄を同時に表示しない。"""
    page = region.page
    original = page.viewport_size
    assert original
    tabs = region.locator(".choice-tabs")
    menu = region.locator(".choice-tabs + .field select, .choice-tabs + select")
    article, number = identity.split("-")
    instruction = BY_ID[article].walkthrough[int(number) - 1].instruction
    captions = {key: text for workflow in WORKFLOWS for key, text in workflow.points}
    page.set_viewport_size({"width": 481, "height": 844})
    expect(tabs).to_be_visible()
    expect(menu).to_be_hidden()
    names = tabs.locator("button").all_text_contents()
    for name, key in zip(names, CHOICE_STEPS[identity], strict=True):
        assert f"［{name}］" in instruction
        assert f"［{name}］" in captions[key], f"[guide-mode-name] {key} と表示中のタブ名が異なります"
    page.set_viewport_size({"width": 480, "height": 844})
    expect(tabs).to_be_hidden()
    expect(menu).to_be_visible()
    choices = menu.locator("option").all_text_contents()
    assert len(choices) == len(names) and all(f"［{choice}］" in instruction for choice in choices)
    page.set_viewport_size(original)


def check_guide_popup(context: BrowserContext, link: Locator, url: str, path: str) -> None:
    """記事中のリンクをクリックし、同じ手順の閲覧専用HTMLが別タブで開くことを確かめる。"""
    destination = url + path.partition("#")[0]
    with (
        context.expect_event(
            "response",
            predicate=lambda response: (
                response.url == destination and response.request.is_navigation_request()
            ),
        ) as loaded,
        context.expect_page() as opened,
    ):
        link.click()
    with opened.value as whole:
        response = loaded.value
        assert (
            response.status == 200 and response.headers["content-type"].split(";", 1)[0] == "text/html"
        )
        expect(whole).to_have_url(url + path)
        whole.wait_for_load_state()
        region = whole.locator("body.guide-whole")
        expect(region).to_be_visible()
        target = region.locator("#guide-target[data-guide-target]")
        expect(target).to_have_count(1)
        expect(target).to_be_visible()
        identity = path.removeprefix("/guide-pages/").removesuffix(".html#guide-target")
        if identity in ("publish-1", "edit-2"):
            article, number = identity.split("-")
            action = BY_ID[article].walkthrough[int(number) - 1].targets[0]
            expect(region.get_by_role("button", name=action, exact=True)).to_have_id("guide-target")
        if identity in ("apply-2", "logs-3"):
            expect(region.locator("a#guide-target")).to_be_visible()
            expect(target).to_have_text("在庫" if identity == "apply-2" else re.compile(r"\S+"))
        if identity in CHOICE_STEPS:
            check_responsive_choices(region, identity)
        if identity.startswith("review-") or identity == "logs-3":
            # 狭い画面で表の途中を開いたときも、赤枠ごと操作箇所が見える。
            whole.set_viewport_size({"width": 320, "height": 840})
            whole.goto(destination)
            whole.goto(url + path)
            expect(target).to_be_in_viewport(ratio=1)
            if identity == "logs-3":
                assert target.evaluate("node => node.getClientRects().length") == 1, (
                    "[guide-log-target] リクエストID全体を一つの赤枠で示す"
                )
            elif identity == "review-1":
                expect(target).to_have_text("利用目的　棚卸")
            else:
                expect(region.get_by_role("textbox", name=re.compile("理由"))).to_be_in_viewport(ratio=1)
            assert target.evaluate("""node => {
                const box = node.getBoundingClientRect(), style = getComputedStyle(node);
                const frame = node.closest('.result-table').getBoundingClientRect();
                const gap = parseFloat(style.outlineWidth) + parseFloat(style.outlineOffset);
                return box.left - gap >= frame.left && box.right + gap <= frame.right;
            }""")
        if path == "/guide-pages/logs-2.html#guide-target":
            expect(region.locator('[data-screen="logs"]')).to_be_visible()
            expect(region.get_by_role("button", name="条件を適用", exact=True)).to_be_visible()
        expect(
            whole.locator(
                "script, iframe, object, form[action], a[href], :is(input, button, select, textarea):enabled"
            )
        ).to_have_count(0)
        expect(whole.locator('meta[http-equiv="Content-Security-Policy"]')).to_have_attribute(
            "content",
            re.compile(r"^default-src 'none';.*form-action 'none'$"),
        )
        assert whole.evaluate("window.opener === null")
        resources = whole.evaluate("performance.getEntriesByType('resource').map(entry => entry.name)")
        assert url + "/ui.css" in resources
        assert all(
            urlsplit(asset).scheme == "data"
            or (asset.startswith(url + "/") and not urlsplit(asset).path.startswith("/api/"))
            for asset in resources
        ), resources


def test_guide_whole_view_modes(
    tmp_path: Path, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """端末とポータルの明暗に従う見本に同じ赤枠を示し、通信や業務操作を行わない。"""
    site = tmp_path / "site"
    shutil.copytree(Path(os.getenv("FRONTEND_DIST", ROOT / "packages/frontend/dist")), site)
    variants = site / "guide-pages"
    monkeypatch.setenv("TSUGITE_GUIDE_PAGES", str(variants))
    env = {
        **os.environ,
        "TSUGITE_DEMO": "1",
        "DATABASE_URL": f"sqlite:///{tmp_path / 'guide-modes.db'}",
        "FRONTEND_DIST": str(site),
    }
    page_colors = {"light": "rgb(247, 249, 252)", "dark": "rgb(23, 31, 45)"}
    inline_colors = {"light": "rgb(255, 255, 255)", "dark": "rgb(27, 36, 53)"}
    suffixes = {"auto": "", "light": "-light", "dark": "-dark"}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        for device in ("light", "dark"):
            with browser.new_context(
                color_scheme=device, viewport={"width": 390, "height": 844}
            ) as context:
                page = context.new_page()
                page.goto(url)
                page.get_by_role("button", name="利用チーム", exact=True).click()
                navigate(page, "APIカタログ")
                guide_page(page.locator("#search"), "apply-1")
                write_mode_variants(variants)
                theme = page.get_by_role("combobox", name="表示モード")
                # 記事を開く前の選択と、記事を開いたまま変更した選択を別々に確認する。
                theme.select_option("light")
                navigate(page, "使い方ガイド")
                page.locator("#guide-grid").get_by_role(
                    "link", name=BY_ID["apply"].title, exact=True
                ).click()
                item = page.locator(".guide-article > ol > li").first
                expect(item).to_be_visible()
                example = item.locator(".guide-preview")
                link = item.get_by_role("link", name="画面全体を表示", exact=False)
                for selected in ("light", "dark", "auto"):
                    if selected != "light":
                        theme.select_option(selected)
                    mode = device if selected == "auto" else selected
                    assert example.evaluate("el => el.inert")
                    expect(example).to_have_css("background-color", inline_colors[mode])
                    path = f"/guide-pages/apply-1{suffixes[selected]}.html#guide-target"
                    assert link.get_attribute("href") == path, (
                        "[guide-preview-current-mode] 別タブの版を選ぶ"
                    )
                    assert link.get_attribute("rel") == "noopener"
                    with context.expect_page() as opened:
                        link.click()
                    with opened.value as whole:
                        whole.wait_for_load_state()
                        expect(whole).to_have_url(url + path)
                        expect(whole.locator(".guide-whole")).to_be_visible()
                        actual = whole.locator("body").evaluate(
                            "el => getComputedStyle(el).backgroundColor"
                        )
                        assert actual == page_colors[mode], (
                            "[guide-preview-static-mode] 指定された配色を描画する"
                        )
                        target = whole.locator("#guide-target")
                        expect(target).to_be_visible()
                        for marker in (example.locator("[data-guide-target]").first, target):
                            expect(marker).to_have_css("outline-color", "rgb(214, 50, 50)")
                            expect(marker).to_have_css("outline-style", "solid")
                            expect(marker, "[guide-mark-stroke]").to_have_css("outline-width", "3px")
                            expect(marker).to_have_css("outline-offset", "2px")
                        assert target.evaluate("el => el.disabled")
                        expect(
                            whole.locator(
                                "script, a[href], :is(input, button, select, textarea):enabled"
                            )
                        ).to_have_count(0)
                        csp = whole.locator('meta[http-equiv="Content-Security-Policy"]')
                        expect(csp).to_have_attribute(
                            "content", re.compile(r"^default-src 'none';.*form-action 'none'$")
                        )
                        assert whole.evaluate("window.opener === null")
                        resources = whole.evaluate(
                            "performance.getEntriesByType('resource').map(entry => entry.name)"
                        )
                        assert url + "/ui.css" in resources
                        # 埋め込みアイコンは通信せず、ネットワークは同一配信元の配布物に限る。
                        assert all(
                            urlsplit(asset).scheme == "data"
                            or (
                                asset.startswith(url + "/")
                                and not urlsplit(asset).path.startswith("/api/")
                            )
                            for asset in resources
                        ), resources
                        capture_image(
                            request.node,
                            "guide/modes",
                            whole,
                            f"{device}-{selected}",
                            f"端末{device}・選択{selected}の閲覧専用画面例",
                        )
                page.get_by_role("button", name="「APIカタログ」を開く").click()
                expect(page).to_have_url(url + "/#/catalog")
        browser.close()


@pytest.mark.parametrize(
    "guide",
    [
        pytest.param(
            guide,
            id=guide.id,
            marks=pytest.mark.case_detail(f"「{guide.title}」の手順と操作先を確認する。"),
        )
        for guide in GUIDES
    ],
)
def test_guide_walkthrough(
    guide_portal: tuple[str, Browser, bool], guide: Guide, request: pytest.FixtureRequest
) -> None:
    """担当する役割で記事を開き、各手順の説明・赤枠・確認結果を読み、案内された業務画面に移れる。"""
    url, browser, verify_popups = guide_portal
    persona = {"利用者": "利用チーム", "提供者": "提供チーム", "管理者": "管理者"}[guide.role]
    with browser.new_context() as context:
        page = context.new_page()
        page.goto(url)
        page.get_by_role("button", name=persona, exact=True).click()
        navigate(page, "使い方ガイド")
        page.locator("#guide-grid").get_by_role("link", name=guide.title, exact=True).click()
        expect(page.get_by_role("heading", name=guide.title, exact=True)).to_be_visible()
        article = page.locator(".guide-article")
        expect(article.get_by_text(guide.prerequisite, exact=True)).to_be_visible()
        steps = article.locator(":scope > ol > li")
        expect(steps).to_have_count(len(guide.walkthrough))
        for number, step in enumerate(guide.walkthrough, 1):
            item = steps.nth(number - 1)
            expect(item.locator(":scope > p")).to_have_text(step.instruction)
            expect(item.locator("figcaption")).to_contain_text(step.location)
            link = item.get_by_role("link", name=f"{step.location}の画面全体を表示（別タブ）")
            path = f"/guide-pages/{guide.id}-{number}.html#guide-target"
            expect(link).to_have_attribute("href", path)
            expect(link).to_have_attribute("target", "_blank")
            expect(link).to_have_attribute("rel", "noopener")
            if verify_popups:
                check_guide_popup(context, link, url, path)
                expect(page).to_have_url(url + "/#/guide/" + guide.id)
                request.node.user_properties.append(
                    (
                        "guide_popup",
                        json.dumps(
                            {
                                "article": guide.id,
                                "step": number,
                                "path": path,
                                "sha": source_sha(),
                            },
                            sort_keys=True,
                        ),
                    )
                )
            preview = item.locator("figure .guide-preview")
            assert preview.evaluate("el => el.inert")
            identity = f"{guide.id}-{number}"
            if identity in CHOICE_STEPS:
                check_responsive_choices(preview, identity)
            for marker in guide_targets(preview, step.targets):
                expect(marker).to_be_visible()
                expect(marker).to_have_css("outline-style", "solid")
                expect(marker).to_have_css("outline-color", "rgb(214, 50, 50)")
                expect(marker).to_have_css("outline-width", "3px")
                expect(marker).to_have_css("outline-offset", "2px")
        expect(article.get_by_text(guide.result, exact=True)).to_be_visible()
        for feature in FEATURES.values():
            if feature.article == guide.id:
                section = article.locator("section").filter(
                    has=page.get_by_role("heading", name=feature.title, exact=True)
                )
                expect(section).to_have_count(1)
                for detail in ("対象：" + feature.role, feature.procedure, feature.result):
                    expect(section.get_by_text(detail, exact=True)).to_be_visible()
        reference = article.get_by_role("link", name="役割別の操作条件と結果を読む")
        with context.new_page() as details:
            details.goto(url + reference.get_attribute("href"))
            expect(details.get_by_role("heading", level=1)).to_have_text(guide.title)
            expect(details.locator("section").first).to_be_visible()
            for key, feature in FEATURES.items():
                if feature.article == guide.id:
                    section = details.locator("#" + key.replace("/", "-"))
                    expect(
                        section.get_by_role("heading", name=feature.title, exact=True)
                    ).to_be_visible()
                    expect(section.get_by_text(feature.procedure, exact=True)).to_be_visible()
                    expect(section.get_by_text(feature.result, exact=True)).to_be_visible()
            expect(details.get_by_role("link", name="操作ガイドに戻る")).to_have_attribute(
                "href", "/#/guide/" + guide.id
            )
        capture_image(request.node, f"guide/{guide.id}", article, "walkthrough", guide.title)
        entry = article.get_by_role("button", name=re.compile(r"^「.+」を開く$"))
        title = entry.inner_text().removeprefix("「").removesuffix("」を開く")
        entry.click()
        expect(page).to_have_url(url + "/#/" + guide.start)
        heading = title + "一覧" if guide.start in {"departments", "projects"} else title
        expect(page.get_by_role("heading", name=heading, exact=True).first).to_be_visible()
