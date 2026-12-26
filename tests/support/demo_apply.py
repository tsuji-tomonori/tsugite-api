"""隔離した実画面で第04編の検索・申請・結果を検証し、字幕付きの試写版を作る。"""

import base64
import os
import subprocess
import sys
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import httpx
from playwright.sync_api import Browser, Locator, Page, expect, sync_playwright

from packages.frontend.src.web_app.content.guide_content import BY_ID
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import inspect_operation, navigate, submit_application
from tests.support.demo_capture import DENIED, DemoCapture, demo_recording
from tests.support.portal_server import ROOT


def _prepare(page: Page) -> str:
    """録画の対象外で架空の在庫APIを公開する。"""
    origin = urlsplit(page.url)
    if origin.scheme != "http" or origin.hostname != "127.0.0.1" or origin.username is not None:
        raise ValueError(DENIED)
    with httpx.Client(base_url=f"http://127.0.0.1:{origin.port}", trust_env=False) as api:
        owner = headers(api, "provider")
        form = {
            **FORM,
            "name": "在庫照会",
            "tags": ["棚卸"],
            "offers": {"production": {"route": "auto"}, "sandbox": {"route": "provider"}},
        }
        product = api.post("/api/apis", headers=owner, json=form).raise_for_status().json()
        path = "/api/apis/" + product["id"]
        publish_asset(api, path, owner).raise_for_status()
        return path


def check_response(data: dict, path: str, automatic: bool) -> str:
    """申請した架空API・環境・申請先に対する期待状態以外は動画にしない。"""
    code, env, state = (
        ("approved", "production", "利用中") if automatic else ("pending", "sandbox", "承認待ち")
    )
    if (data["status"], data["environment"], data["project"], data["asset_id"]) != (
        code,
        env,
        "finance",
        path.split("/")[-1],
    ):
        raise ValueError(DENIED)
    return state


def _apply(page: Page, capture: DemoCapture, automatic: bool) -> list[str]:
    """ガイドの手順と操作対象を対応させ、応答と利用者の一覧が一致した結果だけを撮る。"""
    guide = BY_ID["apply"]
    captions: list[str] = []

    def frame(number: int, key: str, target: Locator, text: str) -> None:
        if number != len(captions) + 1 or key not in guide.walkthrough[number - 1].targets:
            raise ValueError(DENIED)
        expect(target).to_be_visible()
        capture(target)
        captions.append(text)

    path = _prepare(page)
    navigate(page, "APIカタログ")
    search = page.locator("#search")
    if automatic:
        toggle = page.locator(".list-disclosure summary").first
        with capture.operation("apply-1", "click", toggle):
            toggle.click()
            expect(page.get_by_label("タグ", exact=True)).to_be_visible()
        tag = page.get_by_label("タグ", exact=True)
        with capture.operation("apply-1", "select", tag):
            tag.select_option("棚卸")
            expect(tag).to_have_value("棚卸")
        frame(1, "検索", tag, "詳細な検索条件で「棚卸」を選択。\nタグは完全一致で探します。")
    else:
        with capture.operation("apply-1", "input", search):
            search.fill("棚卸し")
            expect(search).to_have_value("棚卸し")
        frame(1, "#search", search, "「棚卸し」を入力して検索。\nキーワードは用途や操作名も探せます。")
    submit = page.get_by_role("button", name="検索", exact=True)
    product = page.get_by_role("link", name="在庫照会", exact=True)
    with capture.operation("apply-1", "keyboard", submit):
        submit.press("Enter")
        expect(page.get_by_text("絞り込み中", exact=True)).to_be_visible()
        expect(product).to_have_attribute("href", "#/api/" + path.split("/")[-1])
    with capture.operation("apply-2", "click", product):
        product.click()
        expect(page.get_by_role("heading", name="API操作一覧")).to_be_visible()
    operation = page.locator(".doc-operation", has_text="GET /items")
    if operation.get_attribute("open") is None:
        with capture.operation("apply-2", "click", operation.locator("summary").first):
            operation = inspect_operation(page, "GET /items")
    else:
        operation = inspect_operation(page, "GET /items")
    response = operation.get_by_role("heading", name="レスポンス")
    expect(operation).to_contain_text("200　在庫")
    frame(
        2, "在庫照会", response, "「在庫照会」を開き、GET /items の\n応答が「200　在庫」か確認します。"
    )
    link = page.get_by_role("link", name="利用申請へ進む")
    frame(3, "利用申請へ進む", link, "目的の操作が見つかったら、\n「利用申請へ進む」を押します。")
    with capture.operation("apply-3", "click", link):
        link.click()
        expect(page.locator("#project")).to_be_visible()
    env, label = ("production", "本番") if automatic else ("sandbox", "検証")
    for selector, value in (("#project", "finance"), ("#grant-kind", "project"), ("#environment", env)):
        field = page.locator(selector)
        if selector == "#grant-kind" and not field.is_visible():
            choice = page.locator("#grant-kind-tab-project")
            with capture.operation("apply-4", "click", choice):
                choice.click()
                expect(field).to_have_value(value)
            continue
        with capture.operation("apply-4", "select", field):
            field.select_option(value)
            expect(field).to_have_value(value)
            if selector == "#environment":
                expect(page.locator("#application-summary-environment")).to_contain_text(label)
    environment = page.locator("#environment")
    frame(
        4,
        "#environment",
        environment,
        f"finance のプロジェクト全員を選択。\n今回は「{label}」環境を申請します。",
    )
    reason = page.locator("#reason")
    with capture.operation("apply-5", "input", reason):
        reason.fill("倉庫の棚卸し")
        expect(reason).to_have_value("倉庫の棚卸し")
    button = page.get_by_role("button", name="申請する", exact=True)
    frame(
        5,
        "申請する",
        button,
        "利用目的に「倉庫の棚卸し」と入力。\n内容を確かめて「申請する」を押します。",
    )
    with capture.operation("apply-5", "click", button):
        with page.expect_response(
            lambda r: r.request.method == "POST" and r.url.endswith(path + "/requests")
        ) as submitted:
            submit_application(page)
        state = check_response(submitted.value.json(), path, automatic)
        if len(captions) != len(guide.walkthrough) or state not in guide.result:
            raise ValueError(DENIED)
        row = page.get_by_role("row").filter(has_text="在庫照会").filter(has_text=f"finance · {label}")
        status = row.locator("strong")
        expect(status).to_have_text(state)
        expect(status).to_be_visible()
    capture(status)
    note = "自動承認され、呼び出せます。" if automatic else "提供者の判断を待ちます。"
    captions.append(f"自分の申請で「{label} · {state}」を確認。\n{note}")
    return captions


def record(browser: Browser, directory: Path, automatic: bool) -> list[str]:
    """操作失敗や結果の矛盾がある場合は途中の画像も残さない。"""
    with demo_recording(browser, directory, operations=True) as (page, capture):
        return _apply(page, capture, automatic)


def _encode(browser: Browser, folder: Path, captions: list[str]) -> None:
    """検査を通過した画像の下に字幕を焼き込み、全場面を5秒ずつ表示する。"""
    with browser.new_context(
        offline=True, java_script_enabled=False, viewport={"width": 390, "height": 952}
    ) as ctx:
        page = ctx.new_page()
        for number, text in enumerate(captions, 1):
            image = base64.b64encode((folder / f"{number}.png").read_bytes()).decode()
            title = f"手順 {number} / 5" if number < 6 else "結果の確認"
            page.set_content(
                '<!doctype html><html lang="ja"><style>body{margin:0;background:#0b203c;color:white;'
                "font:16px/1.45 sans-serif}img{display:block}section{margin:9px 12px;white-space:pre}"
                "b{color:#7be3da;font-size:14px}</style>"
                f'<img src="data:image/png;base64,{image}"><section><b>04　利用申請　｜　{title}</b>\n'
                f"{escape(text)}</section></html>"
            )
            if not page.evaluate(
                "document.body.scrollWidth <= innerWidth && document.body.scrollHeight <= innerHeight"
            ):
                raise ValueError(DENIED)
            page.screenshot(path=folder / f"frame-{number}.png")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-framerate",
            "1/5",
            "-i",
            "frame-%d.png",
            "-vf",
            "fps=25",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "apply.mp4",
        ],
        cwd=folder,
        check=True,
        timeout=120,
    )


def main() -> None:
    """検証・本番は架空の環境名であり、いずれも外部へ接続しない。"""
    output = ROOT / "build" / "demo-media"
    if output.exists() or output.parent.resolve() != ROOT / "build":
        raise ValueError(DENIED)
    subprocess.run([sys.executable, "packages/tools/packaging/build_frontend.py"], cwd=ROOT, check=True)
    output.parent.mkdir(exist_ok=True)
    with (
        sync_playwright() as pw,
        pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None) as browser,
        TemporaryDirectory(dir=output.parent) as tmp,
    ):
        folder = Path(tmp)
        destination = folder / "complete"
        destination.mkdir()
        for mode in ("manual", "auto"):
            base = folder / mode
            base.mkdir()
            captions = record(browser, base, mode == "auto")
            media = base / "demo-media"
            _encode(browser, media, captions)
            (media / "apply.mp4").rename(destination / f"{mode}.mp4")
        destination.rename(output)


if __name__ == "__main__":
    main()
