"""MFAログイン後のカタログ表示と、同じアクセストークンによるCloudFront経由の本人照会・直接アクセス拒否を検証する。"""

import json
import os
import time
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.deployed.account import (
    gateway_origin,
    is_test_consumer,
    portal_origin,
    totp,
    verify_scoped_write_status,
)


def test_public_cloudfront_api() -> None:
    """実配信経路でヘルスとログイン設定を取得でき、未ログインの本人情報取得は拒否される。"""
    origin = portal_origin(os.environ["E2E_PORTAL_URL"])
    with httpx.Client(base_url=origin, timeout=45) as client:
        health = client.get("/api/health")
        assert health.headers.get("x-amz-cf-id")
        assert health.status_code == 200 and health.json() == {"status": "ok"}
        config = client.get("/api/config")
        assert config.status_code == 200 and config.json()["demo"] is False
        assert client.get("/api/me").status_code == 401


@pytest.fixture(scope="module")
def signed_in_consumer():
    """専用利用者として一度だけMFAログインし、画面と本人情報の応答を共有する。"""
    origin = portal_origin(os.environ["E2E_PORTAL_URL"])
    subject = os.environ["E2E_SUBJECT"]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(60_000)
        print("CloudFront のログイン画面を開く", flush=True)
        page.goto(origin)
        assert page.url == origin + "/"
        page.get_by_label("ユーザー名", exact=True).fill(os.environ["E2E_USERNAME"])
        page.get_by_label("パスワード", exact=True).fill(os.environ["E2E_PASSWORD"])
        page.get_by_role("button", name="ログイン", exact=True).click()
        print("パスワード送信後の MFA チャレンジを確認", flush=True)
        page.get_by_role("heading", name="本人確認", exact=True).wait_for()
        # 再実行や並列ジョブで同じコードを使わず、有効期限まで余裕を持って入力する。
        time.sleep(30 - time.time() % 30 + 1)
        code = totp(os.environ["E2E_TOTP_SEED"], int(time.time()))
        page.get_by_label("確認コード", exact=True).fill(code)
        print("MFA を送信して本人情報を照合", flush=True)
        with page.expect_response(origin + "/api/me") as me:
            page.get_by_role("button", name="確認してログイン", exact=True).click()
        assert me.value.status == 200 and is_test_consumer(me.value.json(), subject)
        assert me.value.header_value("x-amz-cf-id")
        try:
            yield page, me.value
        finally:
            browser.close()


def test_consumer_login_and_catalog(signed_in_consumer) -> None:
    """専用利用者の保存可否と、一覧のIDと画面のリンクが同じ配備サンプルを指すことを確認する。"""
    page, me = signed_in_consumer
    root = Path(__file__).resolve().parents[3]
    floor_config = tomllib.loads(
        (root / "deploy/config/scope-compatibility.toml").read_text(encoding="utf-8")
    )
    pin_config = json.loads((root / "deploy/rollback.json").read_text(encoding="utf-8"))
    availability = verify_scoped_write_status(me.json(), floor_config, pin_config)
    print("範囲別設定の保存可否：" + availability, flush=True)
    origin = portal_origin(os.environ["E2E_PORTAL_URL"])
    sample = tomllib.loads((root / "deploy/config/catalog-sample.toml").read_text())
    rail = page.get_by_role("navigation", name="ポータル", exact=True)
    catalog_link = rail.get_by_role("link", name="カタログ", exact=True)
    with page.expect_response(origin + "/api/catalog-page?*"):
        catalog_link.click()
    expect(catalog_link).to_have_attribute("aria-current", "location")
    expect(page.get_by_role("heading", name="APIカタログ", exact=True)).to_be_visible()
    page.get_by_label("キーワードで検索").fill(sample["name"])
    with page.expect_response(origin + "/api/catalog-page?*") as catalog:
        page.get_by_role("button", name="検索", exact=True).click()
    assert catalog.value.status == 200
    data = catalog.value.json()
    assert any(row["id"] == sample["id"] and row["name"] == sample["name"] for row in data["items"])
    page.get_by_role("heading", name=f"API一覧（{data['total']}件）", exact=True).wait_for()
    link = page.get_by_role("table", name="API一覧").locator(f'a[href="#/api/{sample["id"]}"]')
    expect(link).to_be_visible()
    expect(link).to_have_text(sample["name"])


def test_authenticated_origin_boundary(signed_in_consumer) -> None:
    """認証済み画面の本人照会が成功し、Cookieのない照会と直接の入口を拒否する。"""
    page, me = signed_in_consumer
    assert me.status == 200
    cookies = [cookie for cookie in page.context.cookies() if cookie["name"] == "__Host-tsugite-session"]
    assert len(cookies) == 1
    assert cookies[0]["secure"] and cookies[0]["httpOnly"] and cookies[0]["sameSite"] == "Strict"
    status = page.evaluate("""async () => {
        const response = await fetch("/api/me", {
            credentials: "omit",
            headers: {Authorization: "Bearer " + window.portalSession.getItem("access")}
        });
        return response.status;
    }""")
    assert status == 401
    gateway = gateway_origin(os.environ["E2E_GATEWAY_ENDPOINT"])
    authorization = me.request.header_value("authorization")
    if not authorization or not authorization.startswith("Bearer "):
        pytest.fail("本人照会に利用者の認証情報がありません", pytrace=False)
    with httpx.Client(timeout=45, follow_redirects=False) as client:
        direct = client.get(gateway + "/api/me", headers={"Authorization": authorization})
        assert direct.status_code == 403
        if direct.json() != {"detail": "入口を確認してください"}:
            pytest.fail("403の理由が入口拒否と一致しません", pytrace=False)


def test_consumer_inquiry_board(signed_in_consumer) -> None:
    """配備済みのボードで本人の問い合わせを一度の応答で取得し、三列の受付番号と順序を照合する。"""
    page, _ = signed_in_consumer
    origin = portal_origin(os.environ["E2E_PORTAL_URL"])
    with page.expect_response(origin + "/api/inquiry-board?*") as snapshot:
        page.goto(origin + "/#/tasks")
    response = snapshot.value
    assert response.status == 200 and response.header_value("x-amz-cf-id")
    verify_board_snapshot(page, response.json())


def verify_board_snapshot(page, board) -> None:
    """取得したスナップショットと描画された各列の件数・受付順を照合する。"""
    seen = set()
    assert board["awaiting_count"] >= len(board["awaiting"])
    for field in ("unanswered", "awaiting", "completed"):
        rows = board[field]
        assert len(rows) <= 21
        for row in rows:
            assert (row["answer"] is None) == (field == "unanswered")
            assert row["awaiting_confirmation"] == (field == "awaiting")
            assert row["inquiry_id"] not in seen
            seen.add(row["inquiry_id"])
    page.locator("#task-filter-回答待ち").wait_for(timeout=60_000)
    for name, rows in (
        ("回答待ち", board["unanswered"][:20]),
        ("利用者確認待ち", board["awaiting"][:20]),
        ("完了", board["completed"][:20]),
    ):
        page.locator("#task-filter-" + name).click()
        lane = page.get_by_role("region", name=name, exact=True)
        expect(lane).to_be_visible()
        cards = lane.locator('article[id^="inquiry-"]')
        expect(cards).to_have_count(len(rows))
        for index, row in enumerate(rows):
            expect(cards.nth(index)).to_have_id("inquiry-" + row["inquiry_id"])
    page.locator("#task-filter-すべて").click()


def test_deployed_monthly_latency(signed_in_consumer) -> None:
    """配備先の月間集計を専用利用者の画面から呼び出し、DBの応答と画面表示を照合する。"""
    page, _ = signed_in_consumer
    origin = portal_origin(os.environ["E2E_PORTAL_URL"])
    month = datetime.now(UTC).strftime("%Y-%m")
    page.goto(origin + "/#/metrics")
    section = page.locator("section.box").filter(has=page.get_by_role("heading", name="月間p95応答時間"))
    section.get_by_label("対象月").fill(month)
    section.get_by_label("提供環境").select_option("sandbox")
    with page.expect_response(lambda r: r.url.startswith(origin + "/api/metrics/monthly?")) as reply:
        section.get_by_role("button", name="月間p95を集計").click()
    response = reply.value
    assert response.status == 200 and response.header_value("x-amz-cf-id")
    result = response.json()
    conditions = parse_qs(urlsplit(response.url).query)
    assert conditions["month"] == [month]
    assert conditions["environment"] == ["sandbox"]
    assert result["month"] == month
    assert result["environment"] == "sandbox"
    calls, p95 = result["calls"], result["p95_ms"]
    assert isinstance(calls, int) and calls >= 0
    assert (p95 is None) if calls == 0 else isinstance(p95, int) and p95 >= 0
    measured = "該当なし" if p95 is None else f"{p95} ms"
    expect(section).to_contain_text(f"月間p95 {measured}　対象 {calls}件")


def test_deployed_guide_video(signed_in_consumer) -> None:
    """配備した利用者画面の動画と字幕を途中から再生し、他の役割の映像は直接取得も拒否する。"""
    from tests.support.video.browser import verify_denied, verify_start

    page, _ = signed_in_consumer
    revision = os.environ["TSUGITE_GUIDE_REVISION"]
    origin = portal_origin(os.environ["E2E_PORTAL_URL"])
    entry = page.request.get(origin + "/entry.json")
    assert entry.status == 200 and entry.json().get("guide_revision") == revision
    page.goto(origin + "/#/guide/apply")
    trigger = page.locator('.guide-article [data-video-step="apply-3"]')
    with page.expect_response(origin + "/api/guide-videos?revision=" + revision) as library:
        trigger.press("Enter")
    response = library.value
    assert response.status == 200 and response.header_value("x-amz-cf-id")
    assert "no-store" in response.header_value("cache-control")
    data = response.json()
    assert data["revision"] == revision
    movies = {v["edition"]: v for v in data["movies"]}
    assert set(movies) == {*(f"{n:02}" for n in range(1, 9)), "consumer"}
    cue = next(c for c in movies["04"]["cues"] if c["step"] == "apply-3")
    assert cue["start_ms"] > 0 and cue["caption"]
    media = verify_start(page, "04", cue["start_ms"], cue["caption"])
    media.press("Space")
    page.wait_for_function(
        "() => !document.querySelector('#guide-video-media').paused && document.querySelector('#guide-video-media').played.length > 0"
    )
    media.press("Escape")
    expect(trigger).to_be_focused()
    verify_denied(page, revision, data["generation"])
