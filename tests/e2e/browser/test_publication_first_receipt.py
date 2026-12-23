"""実HTTPSの接続回復と同じ初回公開版だけを、公開審査直後の受領表示で確かめる。"""

import json
import os
import re
import secrets
import ssl
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

import httpx
import pytest
from app.core.browser_session import COOKIE, binding
from playwright.sync_api import Page, Response, expect, sync_playwright

from tests.e2e.aws.test_portal import machine_tokens
from tests.support.catalog import FORM
from tests.support.catalog_journey import (
    browser_evidence,
    navigate,
    restore_cognito_session,
    restore_cookie,
)
from tests.support.portal_server import ROOT, serve_portal
from tests.support.screenshots import capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

TITLE = "入出庫予定（合成）"


@dataclass(frozen=True)
class SignedPublicationPortal:
    base: str
    tokens: dict[str, str] = field(repr=False)
    cookies: dict[str, str] = field(repr=False)
    calls: list[tuple[str, str, int]]


@contextmanager
def local_probe_target(folder: Path) -> Iterator[tuple[str, Path, list[tuple[str, str, int]]]]:
    """外部接続なしで初回503・復旧200を返すTLSのHEAD接続先を開く。"""
    seen: list[tuple[str, str, int]] = []

    class Probe(SimpleHTTPRequestHandler):
        def send_head(self) -> None:
            """HEADだけを確認し、GETにファイルも業務応答も返さない。"""
            if self.command != "HEAD":
                self.send_error(405)
                return
            status = 200 if seen else 503
            seen.append((self.command, self.path, status))
            self.send_response(status)
            self.end_headers()

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            """想定外のメソッドも観測し、接続確認だけだったという判定から除外する。"""
            seen.append((getattr(self, "command", "") or "", getattr(self, "path", ""), code))
            super().send_error(code, message, explain)

    ca, key = folder / "probe-cert.pem", folder / "probe-key.pem"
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
            str(ca),
            "-keyout",
            str(key),
        ],
        check=True,
        capture_output=True,
    )
    with ThreadingHTTPServer(("127.0.0.1", 0), Probe) as server:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(ca, key)
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"https://127.0.0.1:{server.server_port}/preview", ca, seen
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture
def signed_publication_portal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[SignedPublicationPortal]:
    """非デモの本人確認とローカルTLSの接続確認だけを本物のポータルで動かす。"""
    signing_key = secrets.token_hex(32)
    monkeypatch.setenv("TOKEN_SIGNING_KEY", signing_key)
    with machine_tokens(tmp_path) as (cfg, tokens), local_probe_target(tmp_path) as (target, ca, seen):
        cfg.update(
            projects=["finance", "supply"],
            targets={
                "sample-sandbox": {
                    "kind": "https",
                    "address": target,
                    "owner": "supply",
                    "environment": "sandbox",
                }
            },
        )
        config = tmp_path / "portal.json"
        config.write_text(json.dumps(cfg))
        local = {
            **os.environ,
            "HUB_SETTINGS_FILE": str(config),
            "SSL_CERT_FILE": str(ca),
            "TSUGITE_DEMO": "0",
            "DATABASE_URL": "sqlite:///" + str(tmp_path / "receipt.db"),
        }
        for key in ("HUB_SETTINGS_PARAMETER", "SPEC_BUCKET", "AWS_LAMBDA_FUNCTION_NAME", "DSQL_HOST"):
            local.pop(key, None)
        cookies = {name: binding(tokens[name]) for name in ("owner", "administrator")}
        with serve_portal(local) as url:
            yield SignedPublicationPortal(url, tokens, cookies, seen)


def submit_draft(api: httpx.Client, owner: dict[str, str]) -> tuple[str, dict]:
    """検証環境の保存済み仕様を同じ商品・同じ版の審査へ進める。"""
    spec = json.loads((ROOT / "docs/examples/stock.openapi.json").read_text())
    spec.update(openapi="3.1.0", info={"title": TITLE, "version": "1.0.0"})
    body = {
        **FORM,
        "name": TITLE,
        "slug": "warehouse-schedule",
        "spec": spec,
        "targets": {"sandbox": "sample-sandbox"},
    }
    draft = api.post("/api/apis", headers=owner, json=body).raise_for_status().json()
    path = "/api/apis/" + draft["id"]
    pending = api.put(path + "/publication", params={"published": True}, headers=owner)
    return path, pending.raise_for_status().json()


def approval_response(response: Response, base: str, path: str) -> bool:
    """成功や失敗を、実際に送った対象商品の公開判断応答だけで受け取る。"""
    return response.request.method == "POST" and response.url == base + path + "/publication-decisions"


def open_review(page: Page, base: str, token: str, cookie: str, theme: str) -> None:
    """既存のナビゲーションと実セッションで、一覧から同じ審査を開く。"""
    restore_cookie(page, base, cookie)
    page.goto(base)
    restore_cognito_session(page, base, token)
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "自分の対応待ち")
    waiting = page.get_by_role("region", name="要対応", exact=True)
    waiting.get_by_role("button", name=re.compile(r"公開承認依頼.*" + re.escape(TITLE))).click()


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            width,
            theme,
            id=case,
            marks=pytest.mark.case_detail(f"幅{width}pxの{theme}で接続復旧を確認"),
        )
        for case, width, theme in DEFAULT_CAPTURE_CASES
    ],
)
def test_first_publication_shows_verified_receipt(
    signed_publication_portal: SignedPublicationPortal,
    request: pytest.FixtureRequest,
    width: int,
    theme: str,
) -> None:
    """実接続回復後、同じ申請と第1版の受領表示を出し、再読込・履歴には残さない。"""
    base = signed_publication_portal.base
    tokens, cookies, calls = (
        signed_publication_portal.tokens,
        signed_publication_portal.cookies,
        signed_publication_portal.calls,
    )

    def headers(name: str) -> dict[str, str]:
        return {"Authorization": "Bearer " + tokens[name], "Cookie": COOKIE + "=" + cookies[name]}

    with httpx.Client(base_url=base, trust_env=False) as api, sync_playwright() as play:
        owner = headers("owner")
        assert api.get("/api/me", headers={"Authorization": owner["Authorization"]}).status_code == 401
        path, pending = submit_draft(api, owner)
        assert calls == [] and pending["published"] is False
        browser = play.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 844})
        try:
            with browser_evidence(request.node, request.node.name, page, page) as capture:
                open_review(page, base, tokens["administrator"], cookies["administrator"], theme)
                detail = page.get_by_role("region", name="タスク詳細")
                field = detail.get_by_label("判断理由")
                reason = "検証の同じ仕様版と公開範囲を確認しました"
                field.fill(reason)
                approve = detail.get_by_role("button", name="この段階を承認", exact=True)
                receipt = page.get_by_role("status").filter(has_text="公開時の接続確認：成功")
                with page.expect_response(lambda res: approval_response(res, base, path)) as first:
                    page.once("dialog", lambda dialog: dialog.accept())
                    approve.press("Enter")
                assert first.value.status == 502 and calls == [("HEAD", "/preview", 503)]
                expect(receipt).to_have_count(0)
                expect(detail.get_by_role("alert")).to_contain_text("接続先または接続権限")
                expect(field).to_have_value(reason)
                held = api.get(path, headers=owner).raise_for_status().json()
                assert (held["revision"], held["published"], held["releases"]) == (
                    pending["revision"],
                    False,
                    [],
                )
                with (
                    page.expect_response(
                        lambda res: res.url == base + path and res.request.method == "GET"
                    ) as verified,
                    page.expect_response(lambda res: approval_response(res, base, path)) as last,
                ):
                    page.once("dialog", lambda dialog: dialog.accept())
                    approve.press("Enter")
                accepted = last.value
                assert (
                    accepted.ok and accepted.request.post_data_json == first.value.request.post_data_json
                )
                assert accepted.request.post_data_json["revision"] == pending["revision"]
                listing, observed = accepted.json(), verified.value.json()
                trace = accepted.headers["x-request-id"]
                assert trace and trace != verified.value.headers["x-request-id"]
                assert listing["id"] == observed["id"] == pending["id"]
                assert listing["owner"] == observed["owner"] == pending["owner"]
                assert listing["revision"] == observed["revision"] > pending["revision"]
                assert listing["published"] is observed["published"] is True
                assert [(r["number"], r["api_version"], r["openapi"]) for r in observed["releases"]] == [
                    (1, "1.0.0", "3.1.0")
                ]
                assert calls == [("HEAD", "/preview", 503), ("HEAD", "/preview", 200)]
                expect(receipt, "[publication-first-receipt]").to_have_count(1)
                expect(receipt).to_contain_text(f"{TITLE}：公開版 1.0.0（第1版）を掲載しました")
                expect(receipt).to_contain_text("判断理由：" + reason)
                expect(receipt).to_contain_text("リクエストID：" + trace)
                assert urlsplit(page.url).fragment.partition("?")[0] == "/tasks"
                if width == 390:
                    assert page.evaluate("document.documentElement.scrollWidth === 390")
                capture_scene(request.node, page, 446, 17, "admin", receipt)
                capture(
                    page,
                    "first-publication-receipt",
                    "接続復旧後に同じ実行・改訂・第1版を照合した一時表示",
                )

                page.reload()
                done = page.get_by_role("region", name="完了", exact=True)
                item = done.get_by_role("button", name=re.compile(r"公開承認依頼.*" + re.escape(TITLE)))
                expect(item).to_have_count(1)
                expect(receipt).to_have_count(0)
                item.click()
                expect(page.get_by_role("region", name="タスク詳細")).to_contain_text(reason)
                expect(receipt).to_have_count(0)
                assert calls == [("HEAD", "/preview", 503), ("HEAD", "/preview", 200)]
        finally:
            browser.close()
