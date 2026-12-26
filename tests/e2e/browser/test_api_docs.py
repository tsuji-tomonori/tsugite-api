"""OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する。"""

import json
import os
import sqlite3
import ssl
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import yaml
from playwright.sync_api import Locator, Page, Route, expect, sync_playwright

from tests.support.catalog import headers, publish_asset
from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.portal_server import ROOT, serve_portal
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES


@contextmanager
def delivery_service(
    folder: Path,
) -> Iterator[tuple[dict[str, str], Path, list[tuple[str, dict[str, list[str]], object, str | None]]]]:
    calls = []

    class Delivery(BaseHTTPRequestHandler):
        def do_HEAD(self) -> None:
            self.send_response(200)
            self.end_headers()

        def do_GET(self) -> None:
            path = urlsplit(self.path)
            sku = path.path.removeprefix("/items/")
            calls.append((path.path, parse_qs(path.query), None, self.headers.get("x-request-id")))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"sku": sku, "stock": 12}).encode())

        def do_POST(self) -> None:
            path = urlsplit(self.path)
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            calls.append((path.path, parse_qs(path.query), body, self.headers.get("x-request-id")))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"cost": body["packages"] * 350, "currency": "JPY"}).encode())

    cert, private = folder / "cert.pem", folder / "private.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-noenc",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-out",
            str(cert),
            "-keyout",
            str(private),
        ],
        check=True,
        capture_output=True,
    )
    with ThreadingHTTPServer(("127.0.0.1", 0), Delivery) as httpd:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, private)
        httpd.socket = tls.wrap_socket(httpd.socket, server_side=True)
        worker = Thread(target=httpd.serve_forever, daemon=True)
        worker.start()
        try:
            yield {"kind": "https", "address": f"https://127.0.0.1:{httpd.server_port}"}, cert, calls
        finally:
            httpd.shutdown()
            worker.join()


def delivery_spec() -> dict[str, Any]:
    packages = {
        "type": "object",
        "required": ["packages"],
        "properties": {"packages": {"type": "integer", "minimum": 1}},
    }
    quote = {
        "type": "object",
        "properties": {"cost": {"type": "integer"}, "currency": {"type": "string"}},
    }
    return {
        "openapi": "3.0.3",
        "info": {"title": "配送見積", "version": "1.0"},
        "components": {
            "parameters": {
                "ParcelId": {
                    "name": "parcel",
                    "examples": {"delivery": {"value": "JP17"}},
                    "in": "path",
                    "required": True,
                    "schema": {"type": "string"},
                }
            },
            "schemas": {"Packages": packages, "Quote": quote},
            "examples": {"estimate": {"value": {"cost": 1050, "currency": "JPY"}}},
        },
        "paths": {
            "/parcels/{parcel}/estimate": {
                "parameters": [{"$ref": "#/components/parameters/ParcelId"}],
                "post": {
                    "summary": "配送料を計算",
                    "description": "荷物の個数から送料を計算します。",
                    "parameters": [
                        {
                            "in": "query",
                            "name": "details",
                            "example": ["price", "arrival"],
                            "schema": {"type": "array", "items": {"type": "string"}},
                        }
                    ],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/Packages"},
                                "example": {"packages": 3},
                            }
                        },
                    },
                    "responses": {
                        "200": {
                            "description": "見積金額",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Quote"},
                                    "examples": {"standard": {"$ref": "#/components/examples/estimate"}},
                                }
                            },
                        },
                        "409": {
                            "description": "受付済み",
                            "content": {"text/plain": {"example": "この配送は受付済みです"}},
                        },
                        "503": {"description": "受付停止", "content": {"text/plain": {}}},
                    },
                },
            }
        },
    }


def assert_action_rows(panel: Locator) -> None:
    """本文入力例、履歴保存、実行の順に独立した行を占め、左端が本文にそろう。"""
    controls = (
        panel.get_by_label("送信するリクエスト本文"),
        panel.get_by_role("button", name="本文の入力例を使用"),
        panel.get_by_role("checkbox", name="パラメータと本文もこの端末の履歴に保存").locator(".."),
        panel.get_by_role("button", name="認証して実行"),
    )
    # 幅変更後にブラウザーがスクロールを補正しても、全要素を同じ座標系で比較する。
    bounds, *boxes = panel.evaluate(
        "(panel, controls) => [panel, ...controls].map(el => el.getBoundingClientRect().toJSON())",
        [control.element_handle() for control in controls],
    )
    bottom = left = None
    for control, box in zip(controls, boxes, strict=True):
        assert box["width"] > 0 and box["height"] > 0
        assert bounds["x"] <= box["x"] and box["x"] + box["width"] <= bounds["x"] + bounds["width"] + 1
        if bottom is not None and left is not None:
            assert box["y"] > bottom, f"{control} が前の行と重なっています"
            assert abs(box["x"] - left) <= 1, f"{control} の左端が本文からずれています"
        left = box["x"]
        bottom = box["y"] + box["height"]


def test_wrapped_history_label_keeps_action_rows(request: pytest.FixtureRequest) -> None:
    """履歴保存の説明が折り返しても、両ボタンとチェック欄が別々の行に収まる。"""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 880, "height": 640})
        page.set_content("""
            <section class="operation-console" lang="ja">
                <label class="field">送信するリクエスト本文<textarea class="form-control"></textarea></label>
                <button class="btn btn-view">本文の入力例を使用</button>
                <label class="scope-choice"><input type="checkbox"><span>パラメータと本文もこの端末の履歴に保存</span></label>
                <button class="btn btn-execute">認証して実行</button>
            </section>
        """)
        frontend = ROOT / "packages/frontend"
        page.add_style_tag(path=frontend / "public/ui.css")
        page.add_style_tag(path=frontend / "src/web_app/pages/discover/listing_detail.css")
        panel = page.locator(".operation-console")
        assert_action_rows(panel)
        page.set_viewport_size({"width": 240, "height": 640})
        assert_action_rows(panel)
        assert panel.locator("label span").evaluate("""el => {
            const text = document.createRange();
            text.selectNodeContents(el);
            return text.getClientRects().length > 1;
        }""")
        capture_image(
            request.node,
            "api-docs",
            panel,
            "console-actions-wrapped",
            "折り返した履歴保存欄と実行ボタンの間隔",
        )
        browser.close()


CAPTURE_VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色でAPIの実行と再開の結果を確認する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色でAPIの実行と再開の結果を確認する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色でAPIの実行と再開の結果を確認する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色でAPIの実行と再開の結果を確認する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色でAPIの実行と再開の結果を確認する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色でAPIの実行と再開の結果を確認する。"),
    ),
)
assert tuple((case.id, *case.values) for case in CAPTURE_VIEWS) == DEFAULT_CAPTURE_CASES


def capture_api_scene(
    request: pytest.FixtureRequest, page: Page, width: int, theme: str, seconds: float, target: Locator
) -> None:
    """直前の操作を実行した幅と配色を変えずに場面証跡を記録する。"""
    assert page.viewport_size and page.viewport_size["width"] == width
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    target.scroll_into_view_if_needed()
    capture_scene(request.node, page, 441, seconds, "consumer", target)


@pytest.mark.parametrize(("scene_width", "scene_theme"), CAPTURE_VIEWS)
def test_openapi_key_console(
    tmp_path: Path, request: pytest.FixtureRequest, scene_width: int, scene_theme: str
) -> None:
    """OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する"""
    with delivery_service(tmp_path) as (target, cert, calls):
        config = tmp_path / "settings.json"
        config.write_text(
            json.dumps(
                {"targets": {"deliver-test": {**target, "owner": "supply", "environment": "sandbox"}}}
            )
        )
        env = {
            **os.environ,
            "TSUGITE_DEMO": "1",
            "HUB_SETTINGS_FILE": str(config),
            "SSL_CERT_FILE": str(cert),
            "DATABASE_URL": "sqlite:///" + str(tmp_path / "app.db"),
        }
        with serve_portal(env) as portal, httpx.Client(base_url=portal, trust_env=False) as api:
            owner, consumer = (headers(api, p) for p in ("provider", "consumer"))
            asset = (
                api.post(
                    "/api/apis",
                    headers=owner,
                    json={
                        "name": "配送見積API",
                        "slug": "delivery-estimate",
                        "summary": "梱包数から送料を取得",
                        "owner": "supply",
                        "targets": {"sandbox": "deliver-test"},
                        "spec": delivery_spec(),
                    },
                )
                .raise_for_status()
                .json()["id"]
            )
            base = "/api/apis/" + asset
            publish_asset(api, base, owner).raise_for_status()
            grant = (
                api.post(
                    base + "/requests",
                    headers=consumer,
                    json={"project": "finance", "environment": "sandbox", "reason": "運賃の概算"},
                )
                .raise_for_status()
                .json()
            )
            api.post(
                "/api/requests/" + grant["id"],
                headers=owner,
                json={"action": "approve", "revision": grant["revision"], "reason": "用途確認"},
            ).raise_for_status()
            key = (
                api.post(
                    "/api/credentials",
                    headers=consumer,
                    json={
                        "project": "finance",
                        "name": "配送の検証",
                        "kind": "personal",
                        "mode": "bearer",
                        "api_ids": [asset],
                    },
                )
                .raise_for_status()
                .json()
            )

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
                page = browser.new_page(viewport={"width": 1280, "height": 1000})
                with browser_evidence(request.node, "api-docs", page, page) as capture:
                    page.goto(portal)
                    page.get_by_role("button", name="利用チーム", exact=True).click()
                    navigate(page, "APIカタログ")
                    page.get_by_role("link", name="配送見積API").click()
                    docs = page.get_by_role("heading", name="API仕様", exact=True).locator("..")
                    operation = docs.locator("details.doc-operation").first
                    expect(operation).not_to_have_attribute("open", "")
                    operation.locator(":scope > summary").press("Enter")
                    preview = docs.get_by_text("模擬実行（送信しない）", exact=True)
                    preview.click()
                    for status, expected in (
                        ("200", '"cost": 1050'),
                        ("409", "この配送は受付済みです"),
                        ("503", "この形式の応答例は仕様に登録されていません。"),
                    ):
                        summary = docs.locator(".mock-responses summary").filter(
                            has_text="HTTP " + status
                        )
                        summary.click()
                        expect(summary.locator("..")).to_contain_text(expected)
                        summary.click()
                    preview.click()
                    assert not calls
                    with sqlite3.connect(tmp_path / "app.db") as db:
                        count = db.execute(
                            "SELECT count(*) FROM invocation_logs WHERE asset_id = ?", (asset,)
                        ).fetchone()
                        assert count == (0,)
                    with page.expect_download() as spec_file:
                        page.get_by_role("button", name="OpenAPI定義をダウンロード").click()
                    assert spec_file.value.suggested_filename.endswith(".openapi.yaml")
                    source = spec_file.value.path().read_text(encoding="utf8")
                    assert source.startswith("openapi:") and yaml.safe_load(source) == delivery_spec()
                    with page.expect_download() as sdk_file:
                        page.get_by_role("button", name="Python SDKをダウンロード").click()
                    assert sdk_file.value.suggested_filename == "tsugite_client.py"
                    sdk_source = sdk_file.value.path().read_text(encoding="utf8")
                    compile(sdk_source, "tsugite_client.py", "exec")
                    assert "def post_parcels_" in sdk_source
                    expect(page.get_by_label("利用目的")).to_have_count(0)
                    # 画面幅の変更に伴うスクロールの影響を避け、両方の座標を同時に読む。
                    check_layout = """stacked => {
                        const columns = document.querySelector(".api-docs .operation-columns");
                        const definition = columns.querySelector(".operation-definition")
                            .getBoundingClientRect();
                        const consoleBox = columns.querySelector(".operation-console")
                            .getBoundingClientRect();
                        return definition.width > 0 && definition.height > 0
                            && consoleBox.width > 0 && consoleBox.height > 0
                            && (stacked ? definition.bottom <= consoleBox.top
                                        : definition.right <= consoleBox.left);
                    }"""
                    panel = docs.locator(".operation-console").first
                    for width in (1280, 961, 390):
                        page.set_viewport_size({"width": width, "height": 900})
                        page.wait_for_function(check_layout, arg=width <= 960)
                        assert_action_rows(panel)
                    capture(
                        panel,
                        "console-actions-mobile",
                        "スマートフォン幅で本文入力例・履歴保存・実行が縦に並ぶ",
                    )
                    page.set_viewport_size({"width": 1280, "height": 1000})
                    capture(
                        panel,
                        "console-actions-desktop",
                        "右側の実行欄で本文入力例・履歴保存・実行の左端がそろう",
                    )
                    schemas = docs.get_by_text("application/json のスキーマ", exact=True)
                    schemas.first.click()
                    request_schema = schemas.first.locator("..").locator("pre")
                    expect(request_schema.locator(".json-number")).to_have_text("1")
                    schemas.nth(1).click()
                    response_schema = schemas.nth(1).locator("..").locator("pre")
                    key_token = response_schema.locator(".json-key").filter(has_text='"currency"')
                    value_token = response_schema.locator(".json-string").filter(has_text='"string"')
                    expect(key_token).to_be_visible()
                    palettes = []
                    for mode in ("dark", "light"):
                        page.get_by_label("表示モード").select_option(mode)
                        colors = tuple(
                            token.evaluate("(el) => getComputedStyle(el).color")
                            for token in (key_token, value_token)
                        )
                        assert colors[0] != colors[1]
                        palettes.append(colors)
                    assert palettes[0] != palettes[1]
                    models = docs.get_by_text("データモデル", exact=True)
                    models.click()
                    model = models.locator("..").locator("pre").first
                    expect(model.locator(".json-number")).to_have_text("1")
                    models.click()
                    response_schema.scroll_into_view_if_needed()
                    capture(
                        page,
                        "specification",
                        "OpenAPIの参照を解決した配送見積のパラメータ・入力と応答のスキーマ",
                    )
                    schemas.first.click()
                    schemas.nth(1).click()
                    page.set_viewport_size({"width": scene_width, "height": 900})
                    page.get_by_label("表示モード").select_option(scene_theme)
                    docs.get_by_label("利用する認証情報と環境").select_option(
                        label="配送の検証（個人） · finance · 検証 · 短期Bearer"
                    )
                    inputs = docs.get_by_role("button", name="入力例を使用", exact=True)
                    inputs.nth(0).click()
                    inputs.nth(1).click()
                    docs.get_by_role("button", name="本文の入力例を使用").click()
                    expect(docs.get_by_label("parcel（path）")).to_have_value("JP17")
                    run = docs.get_by_role("button", name="認証して実行")
                    capture_api_scene(
                        request, page, scene_width, scene_theme, 4, docs.get_by_label("parcel（path）")
                    )
                    held: list[Route] = []
                    page.route("**/token-exchange", lambda route: held.append(route))
                    with page.expect_request(lambda req: req.url.endswith("/token-exchange")):
                        run.click()
                    busy = docs.locator('button[aria-busy="true"]')
                    expect(busy).to_be_disabled()
                    expect(busy).to_contain_text("実行中")
                    capture(
                        busy, "busy-hourglass", "送信中のボタンの右側に文字と同色の砂時計が表示される"
                    )
                    with page.expect_response(lambda r: "/invoke/" in r.url) as invocation:
                        held[0].continue_()
                    page.unroute("**/token-exchange")
                    expect(run).to_be_enabled()
                    assert invocation.value.status == 200
                    cmd = docs.locator('[id$="-curl"]')
                    expect(cmd).to_contain_text(invocation.value.url)
                    expect(cmd).to_contain_text("${ACCESS_TOKEN}")
                    expect(cmd).to_contain_text('"packages": 3')
                    assert "tst_" not in cmd.inner_text()
                    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
                    copy = docs.get_by_role("button", name="コマンドをコピー")
                    audit = docs.get_by_role("button", name="この実行の業務操作履歴")
                    for width in (1280, 390):
                        page.set_viewport_size({"width": width, "height": 900})
                        copy.click()
                        expect(docs.get_by_role("status")).to_have_text("✓ コピーしました")
                        first, second = copy.bounding_box(), audit.bounding_box()
                        assert first and second
                        assert (
                            max(
                                second["x"] - first["x"] - first["width"],
                                second["y"] - first["y"] - first["height"],
                            )
                            >= 15.5
                        )
                    capture(
                        cmd.locator(".."),
                        "curl-copied",
                        "スマートフォン幅でのボタンの間隔とコピー完了表示",
                    )
                    page.set_viewport_size({"width": scene_width, "height": 900})
                    assert page.evaluate("navigator.clipboard.readText()") == cmd.inner_text()
                    trace = invocation.value.headers["x-request-id"]
                    expect(docs.locator('pre[aria-live="polite"]')).to_contain_text(trace)
                    expect(docs.locator('pre[aria-live="polite"]')).to_contain_text('"cost": 1050')
                    assert calls == [
                        (
                            "/parcels/JP17/estimate",
                            {"details": ["price", "arrival"]},
                            {"packages": 3},
                            trace,
                        )
                    ]
                    capture(
                        page,
                        "response",
                        "選んだ個人キーでHTTPSの配送見積を呼び出し、3個分の1,050円とリクエストIDを確認",
                    )
                    capture_api_scene(
                        request,
                        page,
                        scene_width,
                        scene_theme,
                        8,
                        docs.locator('pre[aria-live="polite"]'),
                    )
                    api.delete("/api/keys/" + key["id"], headers=consumer).raise_for_status()
                    run.click()
                    expect(docs.locator('pre[aria-live="polite"]')).to_contain_text("HTTP 401")
                    assert len(calls) == 1
                    capture(
                        page,
                        "revoked",
                        "同じ画面のキーを失効させて再実行。HTTP 401で停止し、配送見積への転送は計1回",
                    )
                    navigate(page, "APIクライアント")
                    page.get_by_label("API商品", exact=True).select_option(label="配送見積API")
                    expect(page.get_by_role("button", name="この操作を実行")).to_have_count(0)
                    api.post(
                        "/api/credentials",
                        headers=consumer,
                        json={
                            "project": "finance",
                            "name": "配送アプリ",
                            "kind": "personal",
                            "mode": "app",
                            "api_ids": [asset],
                        },
                    ).raise_for_status()
                    legacy = (
                        api.post(
                            "/api/keys",
                            headers=consumer,
                            json={
                                "name": "配送用キー",
                                "kind": "personal",
                                "project": "finance",
                                "api_ids": [asset],
                            },
                        )
                        .raise_for_status()
                        .json()
                    )
                    navigate(page, "APIカタログ")
                    page.get_by_role("link", name="配送見積API").click()
                    page.locator("details.doc-operation > summary").first.press("Enter")
                    page.get_by_role("button", name="この操作をAPIクライアントで試す").first.click()
                    expect(page.get_by_label("API商品", exact=True)).to_have_value(asset)
                    expect(page.get_by_label("OpenAPIの操作")).to_have_value(
                        "POST /parcels/{parcel}/estimate"
                    )
                    expect(page.get_by_text("対象環境　検証 · finance")).to_be_visible()
                    expect(page.locator("#console-destination")).to_contain_text(
                        "POST /api/invoke/delivery-estimate/sandbox/finance/parcels/"
                    )
                    capture(
                        page, "operation-context", "配送見積の商品・操作・検証環境をAPI仕様から引き継ぐ"
                    )
                    page.locator("#console-call-save-inputs").check()
                    page.get_by_label("parcel（path）").fill("JP18")
                    page.get_by_label("送信するリクエスト本文").fill('{"packages":2}')
                    page.get_by_role("button", name="この操作を実行").click()
                    expect(page.locator("#console-call-response")).to_contain_text('"cost": 700')
                    assert calls[-1][:3] == ("/parcels/JP18/estimate", {}, {"packages": 2})
                    capture(page, "console-oauth", "ログイン中の利用者が承認済みの環境で配送見積を取得")

                    before_resume = len(calls)
                    page.get_by_role("link", name="実行履歴を開く").click()
                    entry = (
                        page.get_by_role("table", name="実行履歴")
                        .get_by_role("row")
                        .filter(has_text="配送見積API")
                        .first
                    )
                    expect(
                        entry.get_by_role("cell", name="POST /parcels/{parcel}/estimate")
                    ).to_be_visible()
                    expect(entry.get_by_role("cell", name="検証", exact=True)).to_be_visible()
                    expect(entry).to_contain_text("finance")
                    restore = entry.get_by_role("link", name="入力画面に戻す", exact=True)
                    expect(entry).to_contain_text("HTTP 200")
                    assert len(calls) == before_resume
                    capture_api_scene(request, page, scene_width, scene_theme, 27, restore)
                    restore.click()
                    page.reload()
                    expect(page.get_by_label("parcel（path）")).to_have_value("JP18", timeout=30000)
                    expect(page.get_by_label("送信するリクエスト本文")).to_have_value('{"packages":2}')
                    expect(page.locator("#console-call-response")).not_to_contain_text('"cost": 700')
                    assert len(calls) == before_resume, (
                        "[history-resume-no-send] 履歴を開く操作だけでは送信しない"
                    )
                    capture_api_scene(
                        request, page, scene_width, scene_theme, 31, page.get_by_label("parcel（path）")
                    )
                    with page.expect_response(
                        lambda result: "/parcels/JP18/estimate" in result.url
                    ) as rerun:
                        page.get_by_role("button", name="この操作を実行").press("Enter")
                    result = page.locator("#console-call-response")
                    expect(result).to_contain_text('"cost": 700')
                    rerun_id = rerun.value.headers["x-request-id"]
                    expect(result).to_contain_text(rerun_id)
                    assert rerun.value.status == 200 and len(calls) == before_resume + 1
                    assert calls[-1] == ("/parcels/JP18/estimate", {}, {"packages": 2}, rerun_id)
                    assert calls[-2][3] != rerun_id
                    capture(
                        result, "history-rerun-result", "履歴の値を使って再実行し、新しい応答とIDを照合"
                    )
                    capture_api_scene(request, page, scene_width, scene_theme, 35, result)
                    recent = page.get_by_role("region", name="最近使ったAPI")
                    favorite = page.get_by_role("region", name="お気に入りのAPI")
                    page.get_by_role("button", name="お気に入りに追加").click()
                    expect(favorite).to_be_visible()
                    page.reload()
                    expect(favorite.get_by_role("link", name="配送見積API")).to_be_visible(timeout=30000)
                    expect(recent.get_by_role("button")).to_have_count(0)
                    for width in (390, 1280):
                        page.set_viewport_size({"width": width, "height": 1000})
                        history_link = recent.get_by_role("link", name="実行履歴を開く")
                        product_link = recent.get_by_role("link", name="配送見積API")
                        gap = recent.evaluate(
                            "(el, [a, b]) => b.getBoundingClientRect().top - a.getBoundingClientRect().bottom",
                            [history_link.element_handle(), product_link.element_handle()],
                        )
                        assert gap >= 8
                    capture(page, "request-resume", "お気に入りと最近使ったAPIから配送見積を開ける")
                    page.get_by_role("button", name="お気に入りから外す").click()
                    expect(favorite).to_have_count(0)
                    expect(recent.get_by_role("link", name="配送見積API")).to_be_visible()

                    endpoint = (
                        portal + "/api/invoke/delivery-estimate/sandbox/finance/parcels/JP19/estimate"
                    )
                    previous_calls = len(calls)
                    page.set_viewport_size({"width": scene_width, "height": 900})
                    expect(page.locator("#manual-url")).to_be_hidden()
                    page.get_by_role("button", name="URL直接入力", exact=True).press("Enter")
                    expect(page.locator("#console-panel-approved")).to_be_hidden()
                    expect(page.locator("#manual-url")).to_be_visible()
                    assert len(calls) == previous_calls
                    selected = page.get_by_label("APIキー（任意）", exact=True)
                    expect(selected).to_have_value("")
                    page.locator("#manual-url").fill(endpoint)
                    page.locator("#manual-method").select_option("POST")
                    page.locator("#manual-headers").fill("Content-Type: application/json")
                    page.locator("#manual-body").fill('{"packages":4}')
                    manual_send = page.get_by_role("button", name="指定したURLに送信")
                    expect(page.locator("#manual-url")).to_have_value(endpoint)
                    capture_api_scene(
                        request, page, scene_width, scene_theme, 16, page.locator("#manual-url")
                    )
                    for label in (
                        "配送アプリ（個人） · finance · アプリ",
                        "配送用キー（個人） · finance · APIキー",
                    ):
                        selected.select_option(label=label)
                        if label.startswith("配送用キー"):
                            expect(selected.locator("option:checked")).to_have_text(label)
                            capture_api_scene(request, page, scene_width, scene_theme, 19, selected)
                        with page.expect_response(endpoint) as manual_result:
                            manual_send.click()
                        assert manual_result.value.status == 200
                        expect(page.locator("#manual-response")).to_contain_text('"cost": 1400')
                        assert calls[-1][:3] == ("/parcels/JP19/estimate", {}, {"packages": 4})
                    capture(
                        page,
                        "console-url-key",
                        "配送用キーを選び、秘密値を入力せずに直接指定したURLから送料を取得",
                    )
                    api.delete("/api/keys/" + legacy["id"], headers=consumer).raise_for_status()
                    manual_send.click()
                    expect(page.locator("#manual-response")).to_contain_text("HTTP 401")

                    url = "https://example.test/status"
                    page.route(
                        url,
                        lambda route: route.fulfill(
                            status=202, body="accepted", headers={"Access-Control-Allow-Origin": "*"}
                        ),
                    )
                    page.get_by_label("リクエストURL", exact=True).fill(url)
                    manual_send.click()
                    expect(page.locator("#manual-response")).to_contain_text("呼び出しURLを指定")
                    selected.select_option("")
                    page.locator("#manual-method").select_option("GET")
                    page.locator("#manual-headers").fill("")
                    page.locator("#manual-body").fill("")
                    with page.expect_request(url) as outgoing:
                        page.get_by_role("button", name="指定したURLに送信").click()
                    expect(page.locator("#manual-response")).to_contain_text("HTTP 202")
                    assert "authorization" not in outgoing.value.all_headers()
                    capture(page, "console-url", "手入力したURLからの応答とHTTPステータスを表示")
                browser.close()
            request.node.user_properties.append(
                (
                    "finding",
                    "ブラウザーのAPI仕様で個人キーを選び、パス・クエリ・JSON本文を入力。HTTPS接続先で受け取った3個に対し1,050円を計算。応答と接続先のリクエストIDを照合し、キー失効後の転送が0件であることを確認。",
                )
            )


def test_schema_colors_and_native_copy(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """3種類のスキーマで5種類の色を区別し、ドラッグ選択からコピーしたJSONの書式と値を保つ。"""
    from tests.support.catalog import FORM
    from tests.support.catalog_journey import open_guide_action

    name = "書式を確認するAPI"
    text = '在庫 "A"\\\n<tag>&'
    schemas = {
        kind: {
            "title": kind,
            "type": "object",
            "example": {"label": text, "quantity": -12.5, "enabled": True, "done": False, "note": None},
        }
        for kind in ("Request", "Response", "Model")
    }

    def reference(kind: str) -> dict[str, dict[str, str]]:
        return {"schema": {"$ref": "#/components/schemas/" + kind}}

    body = {**reference("Request"), "example": schemas["Request"]["example"]}
    spec = {
        "openapi": "3.0.3",
        "info": {"title": name, "version": "1.0"},
        "components": {"schemas": schemas},
        "paths": {
            "/items": {
                "post": {
                    "requestBody": {"content": {"application/json": body}},
                    "responses": {
                        "200": {
                            "description": "在庫の応答",
                            "content": {"application/json": reference("Response")},
                        }
                    },
                }
            }
        },
    }
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        owner = headers(api, "provider")
        asset = (
            api.post(
                "/api/apis",
                headers=owner,
                json={**FORM, "name": name, "spec": spec},
            )
            .raise_for_status()
            .json()
        )
        publish_asset(api, "/api/apis/" + asset["id"], owner).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1280, "height": 1000})
        page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=url)
        page.goto(url)
        page.get_by_role("button", name="利用チーム", exact=True).click()
        open_guide_action(page, "APIを探して利用を申請する", "APIカタログ")
        page.get_by_role("link", name=name, exact=True).click()
        docs = page.get_by_role("heading", name="API仕様", exact=True).locator("..")
        definition = docs.locator(".operation-definition")
        disclosures = definition.get_by_text("application/json のスキーマ", exact=True)
        expect(disclosures).to_have_count(2)
        expect(definition.get_by_role("heading", name="リクエスト本文")).to_be_visible()
        expect(definition.get_by_role("heading", name="レスポンス")).to_be_visible()
        request_block = disclosures.nth(0).locator("..").locator("pre")
        response_block = disclosures.nth(1).locator("..").locator("pre")
        models = docs.get_by_text("データモデル", exact=True)
        model_block = docs.get_by_role("heading", name="Model", exact=True).locator(
            "xpath=following-sibling::pre[1]"
        )
        examples = (request_block, response_block, model_block)
        light_colors: dict[str, dict[str, str]] = {}
        for mode in ("light", "dark"):
            page.get_by_label("表示モード").select_option(mode)
            # 設定の再描画で閉じた場合だけ、各スキーマを開き直す。
            for block, disclosure in zip(
                examples, (disclosures.nth(0), disclosures.nth(1), models), strict=True
            ):
                if not block.is_visible():
                    disclosure.click()
                expect(block).to_be_visible()

            for kind, block in zip(schemas, examples, strict=True):
                original = json.dumps(schemas[kind], ensure_ascii=False, indent=2)
                assert block.text_content() == original
                colors = block.evaluate(
                    """(el, tokens) => Object.fromEntries(tokens.map(([kind, value]) => {
                        const marks = [...el.querySelectorAll('.json-' + kind)];
                        const node = marks.find(mark => mark.textContent === value);
                        return [kind, node ? getComputedStyle(node).color : null];
                    }))""",
                    [
                        ["key", '"label"'],
                        ["string", json.dumps(text, ensure_ascii=False)],
                        ["number", "-12.5"],
                        ["boolean", "true"],
                        ["null", "null"],
                    ],
                )
                assert all(colors.values()) and len(set(colors.values())) == 5, (
                    f"[schema-token-colors] {mode}・{kind} {colors}"
                )
                expect(block.locator(".json-boolean")).to_have_text(["true", "false"])
                if mode == "light":
                    light_colors[kind] = colors
                else:
                    assert all(colors[token] != light_colors[kind][token] for token in colors)

                # 実際の文字の位置を調べ、ユーザーと同じドラッグとCtrl+Cで選択・コピーする。
                block.scroll_into_view_if_needed()
                start, end = block.evaluate("""el => {
                    const rect = (node, offset) => {
                        const range = new Range();
                        range.setStart(node, offset);
                        range.setEnd(node, offset + 1);
                        return range.getBoundingClientRect();
                    };
                    const first = rect(el.firstChild, 0);
                    const last = rect(el.lastChild, el.lastChild.length - 1);
                    return [[first.left + 0.2, first.top + first.height / 2],
                            [last.right + 0.2, last.top + last.height / 2]];
                }""")
                page.evaluate("window.getSelection().removeAllRanges()")
                page.evaluate("navigator.clipboard.writeText('unset')")
                page.mouse.move(*start)
                page.mouse.down()
                page.mouse.move(*end, steps=12)
                page.mouse.up()
                assert page.evaluate("window.getSelection().toString()") == original, (
                    f"[schema-native-selection] {mode}・{kind} の字下げまたは内容が失われました"
                )
                page.keyboard.press("Control+c")
                assert page.evaluate("navigator.clipboard.readText()") == original, (
                    f"[schema-native-copy] {mode}・{kind} の字下げまたは内容が失われました"
                )
                page.evaluate("window.getSelection().removeAllRanges()")
                if kind == "Request":
                    capture_image(
                        request.node, "schema-copy", page, f"schema-{mode}", f"{mode}のスキーマ表示"
                    )
        browser.close()


@pytest.mark.parametrize(("width", "theme"), CAPTURE_VIEWS)
def test_chapter07_manual_production_stock_result(
    tmp_path: Path, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """隔離した本番設定へ直接GETし、表示の結果を実応答と一度の転送で照合する。"""
    with delivery_service(tmp_path) as (target, cert, calls):
        config = tmp_path / "settings.json"
        config.write_text(
            json.dumps(
                {"targets": {"stock-local": {**target, "owner": "supply", "environment": "production"}}}
            )
        )
        env = {
            **os.environ,
            "TSUGITE_DEMO": "1",
            "HUB_SETTINGS_FILE": str(config),
            "SSL_CERT_FILE": str(cert),
            "DATABASE_URL": "sqlite:///" + str(tmp_path / "app.db"),
        }
        spec = {
            "openapi": "3.0.3",
            "info": {"title": "合成倉庫在庫", "version": "1"},
            "paths": {
                "/items/{sku}": {
                    "get": {
                        "parameters": [
                            {
                                "name": "sku",
                                "in": "path",
                                "required": True,
                                "schema": {"type": "string"},
                                "example": "ST-01",
                            }
                        ],
                        "responses": {"200": {"description": "在庫"}},
                    }
                },
            },
        }
        with serve_portal(env) as portal, httpx.Client(base_url=portal, trust_env=False) as api:
            owner, consumer = (headers(api, role) for role in ("provider", "consumer"))
            asset = (
                api.post(
                    "/api/apis",
                    headers=owner,
                    json={
                        "name": "合成倉庫在庫",
                        "slug": "manual-stock",
                        "summary": "合成在庫照会",
                        "owner": "supply",
                        "targets": {"production": "stock-local"},
                        "spec": spec,
                    },
                )
                .raise_for_status()
                .json()
            )
            detail = "/api/apis/" + asset["id"]
            publish_asset(api, detail, owner).raise_for_status()
            grant = (
                api.post(
                    detail + "/requests",
                    headers=consumer,
                    json={
                        "project": "finance",
                        "environment": "production",
                        "reason": "在庫数の照会",
                    },
                )
                .raise_for_status()
                .json()
            )
            api.post(
                "/api/requests/" + grant["id"],
                headers=owner,
                json={
                    "action": "approve",
                    "revision": grant["revision"],
                    "reason": "照会を承認",
                },
            ).raise_for_status()
            key_id = (
                api.post(
                    "/api/keys",
                    headers=consumer,
                    json={
                        "name": "合成照会キー",
                        "kind": "personal",
                        "project": "finance",
                        "api_ids": [asset["id"]],
                    },
                )
                .raise_for_status()
                .json()["id"]
            )
            with sync_playwright() as playwright:
                with playwright.chromium.launch(
                    executable_path=os.getenv("CHROMIUM_PATH") or None
                ) as browser:
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    page.goto(portal)
                    page.get_by_role("button", name="利用チーム", exact=True).click()
                    page.get_by_label("表示モード", exact=True).select_option(theme)
                    navigate(page, "APIクライアント")
                    page.get_by_role("button", name="URL直接入力", exact=True).press("Enter")
                    url = portal + "/api/invoke/manual-stock/production/finance/items/ST-01"
                    page.get_by_label("リクエストURL", exact=True).fill(url)
                    page.get_by_label("HTTPメソッド", exact=True).select_option("GET")
                    page.get_by_label("APIキー（任意）", exact=True).select_option(
                        label="合成照会キー（個人） · finance · APIキー"
                    )
                    expect(page.locator("#manual-headers")).to_have_value("")
                    expect(page.locator("#manual-body")).to_have_value("")
                    expect(page.locator("#manual-save-inputs")).not_to_be_checked()
                    assert not calls
                    output = page.locator("#manual-response")
                    run = page.get_by_role("button", name="指定したURLに送信", exact=True)
                    with page.expect_response(url) as result:
                        run.press("Enter")
                    assert result.value.status == 200
                    assert result.value.json() == {"sku": "ST-01", "stock": 12}
                    trace = result.value.headers["x-request-id"]
                    assert trace and calls == [("/items/ST-01", {}, None, trace)]
                    expect(output).to_contain_text("リクエストID　" + trace)
                    rendered = output.inner_text()
                    headline, elapsed, stamp, body = rendered.split("\n", 3)
                    assert headline == "HTTP 200" and stamp == "リクエストID　" + trace
                    label, _, measured = elapsed.partition("　")
                    assert label == "所要時間（ブラウザー計測）" and measured.endswith(" ms")
                    assert float(measured.removesuffix(" ms")) > 0
                    assert json.loads(body) == {"sku": "ST-01", "stock": 12}
                    capture_image(
                        request.node,
                        request.node.name,
                        page,
                        "manual-stock-result",
                        "本番設定の合成GETのステータス・応答・計測時間・リクエストID",
                    )
                    capture_api_scene(request, page, width, theme, 23, output)

                    api.delete("/api/keys/" + key_id, headers=consumer).raise_for_status()
                    run.press("Enter")
                    expect(output).to_contain_text("HTTP 401")
                    expect(output).not_to_contain_text(trace)
                    expect(output).not_to_contain_text('"stock"')
                    assert calls == [("/items/ST-01", {}, None, trace)]
