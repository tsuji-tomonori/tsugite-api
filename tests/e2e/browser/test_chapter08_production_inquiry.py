"""本番用の合成ログを選び、運営へ送信する前の問い合わせを照合する。"""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Locator, Page, Request, Response, Route, expect

from tests.e2e.browser.test_dashboard_logs_demo_scenes import VIEWS
from tests.e2e.browser.test_personal_review_board import tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, publish
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.portal_server import ROOT
from tests.support.screenshots import capture_scene
from tests.support.video import RECORDER

PRODUCT = "第8編の合成在庫API"
PROJECT = "chapter08-logistics"
PROJECT_NAME = "合成物流プロジェクト"
REQUEST_ID = "ch08-own-production-failure"
NEIGHBOR = "ch08-own-production-ok"
CALLED = datetime(2026, 12, 1, 6, 42, 0, tzinfo=UTC)
RESPONDED = CALLED + timedelta(milliseconds=1280)
WINDOW_DAY = "2026-12-01"
WINDOW_START = "2026-12-01T06:00:00Z"
WINDOW_END = "2026-12-01T07:00:00Z"


def prepare_log(portal: PortalSession, database: Path) -> dict[str, str]:
    """通常の提供・承認経路で本番用の合成権利を作り、隔離DBに合成記録を置く。"""
    api, _, _ = portal
    admin, provider, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    me = api.get("/api/me", headers=user).raise_for_status().json()
    subject = me["subject"]
    api.put(
        f"/api/workspace/units/{PROJECT}",
        headers=admin,
        json={"name": PROJECT_NAME, "kind": "project"},
    ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": PROJECT, "subject": subject, "leader": False},
    ).raise_for_status()
    resource, product = publish(
        api,
        provider,
        {
            **FORM,
            "name": PRODUCT,
            "slug": "chapter08-production-stock",
            "offers": {"production": {"route": "provider"}},
        },
    )
    asset = product["id"]
    pending = (
        api.post(
            resource + "/requests",
            headers=user,
            json={"project": PROJECT, "environment": "production", "reason": "合成の利用目的"},
        )
        .raise_for_status()
        .json()
    )
    assert pending["status"] == "pending"
    approved = (
        api.post(
            "/api/requests/" + pending["id"],
            headers=provider,
            json={"action": "approve", "revision": pending["revision"], "reason": "合成の承認"},
        )
        .raise_for_status()
        .json()
    )
    assert (approved["asset_id"], approved["project"], approved["environment"], approved["status"]) == (
        asset,
        PROJECT,
        "production",
        "approved",
    )
    stamp = RESPONDED.replace(tzinfo=None).isoformat(sep=" ")
    # 本番は商品設定の論理環境だけ。外部の障害や外部通信を起こさず、実APIが読む合成502を用意する。
    with sqlite3.connect(database) as db:
        for key, status, diagnostics in (
            (
                REQUEST_ID,
                502,
                json.dumps(
                    {
                        "reason": "upstream_unavailable",
                        "started_at": CALLED.isoformat(),
                        "responded_at": RESPONDED.isoformat(),
                    }
                ),
            ),
            (NEIGHBOR, 200, "{}"),
        ):
            db.execute(
                """INSERT INTO invocation_logs (
                    request_id, at, actor, owner, project, asset_id, environment,
                    method, operation, status, duration_ms, diagnostics
                ) VALUES (?, ?, ?, ?, ?, ?, 'production', 'GET', '/items', ?, 1280, ?)""",
                (key, stamp, subject, FORM["owner"], PROJECT, asset, status, diagnostics),
            )
    return user


def select_fixed_period(page: Page) -> None:
    """今の時計ではなく、通常の本人ログ画面から固定のUTC期間を検索する。"""
    panel = page.locator("summary").filter(has_text="検索条件")
    panel.click()
    page.get_by_label("期間", exact=True).select_option("custom")
    page.get_by_label("開始日", exact=True).fill(WINDOW_DAY)
    page.get_by_label("終了日", exact=True).fill(WINDOW_DAY)
    page.get_by_label("開始時刻（UTC）", exact=True).fill("06:00")
    page.get_by_label("終了時刻（UTC）", exact=True).fill("07:00")
    with page.expect_response(
        lambda result: result.request.method == "GET" and urlsplit(result.url).path == "/api/access-logs"
    ) as observed:
        page.get_by_role("button", name="条件を適用", exact=True).press("Enter")
    response = observed.value
    assert response.ok
    query = parse_qs(urlsplit(response.url).query)
    assert (query["scope"], query["start"], query["end"]) == (["personal"], [WINDOW_START], [WINDOW_END])
    assert {
        row["request_id"]: (row["status"], row["project"], row["environment"]) for row in response.json()
    } == {REQUEST_ID: (502, PROJECT, "production"), NEIGHBOR: (200, PROJECT, "production")}


def record_chapter_scene(case: pytest.Item, page: Page, target: Locator) -> None:
    """一度撮影した正式な場面を、既存の受入試験の画像名でも参照する。"""
    if not (ROOT / ".git").exists():
        return
    capture_scene(case, page, 442, 17, "consumer", target)
    if RECORDER.get():
        return
    kind, raw = case.user_properties[-1]
    assert kind == "ui_scene"
    scene = json.loads(raw)
    directory = ROOT / "artifacts" / "screenshots" / "chapter08-inquiry-probe" / case.callspec.id
    directory.mkdir(parents=True, exist_ok=True)
    for key, name, caption in (
        ("image", "log-inquiry-empty", "同じ本人ログを指定し、送信前の空欄にフォーカス"),
        ("highlight", "log-inquiry-empty-highlight", "同じ場面の操作位置に赤枠"),
    ):
        data = (ROOT / "artifacts" / scene[key]).read_bytes()
        assert sha256(data).hexdigest() == scene[key + "_sha256"]
        alias = directory / (name + ".png")
        alias.write_bytes(data)
        case.user_properties.append(
            ("screenshot", alias.relative_to(ROOT / "artifacts").as_posix() + "|" + caption)
        )
    assert scene["image_sha256"] != scene["highlight_sha256"]


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_chapter08_opens_empty_production_log_inquiry(
    portal_session: PortalSession, tmp_path: Path, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """通常の本人ログから、選んだ本番用の同一ID・運営宛・空欄の送信直前を確認する。"""
    api, page, _ = portal_session
    user = prepare_log(portal_session, tmp_path / "portal.db")
    writes: list[Request] = []

    def watch(out: Request) -> None:
        if out.method == "POST" and urlsplit(out.url).path == "/api/inquiries":
            writes.append(out)

    page.on("request", watch)
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "アクセスログ")
    expect(page.get_by_role("heading", name="アクセスログ", exact=True)).to_be_visible()
    select_fixed_period(page)
    listing = page.get_by_role("table", name="アクセスログ一覧", exact=True)
    expect(listing.get_by_role("link", name=NEIGHBOR, exact=True)).to_be_visible()
    link = listing.get_by_role("link", name=REQUEST_ID, exact=True)
    tab_to(page, link)
    link.press("Enter")
    tabs = page.get_by_role("navigation", name="アクセスログ詳細の表示", exact=True)
    detail = tabs.get_by_role("link", name="リクエスト", exact=True)
    inquiry = tabs.get_by_role("link", name="問い合わせ", exact=True)
    expect(detail).to_have_attribute("aria-current", "page")
    tab_to(page, inquiry)
    inquiry.press("Enter")
    expect(inquiry).to_have_attribute("aria-current", "page")
    expect(detail).not_to_have_attribute("aria-current", "page")
    summary = page.get_by_role("region", name="問い合わせ対象の呼び出し", exact=True)

    def check(label: str, expected: str) -> None:
        row = summary.get_by_role("row").filter(
            has=page.get_by_role("rowheader", name=label, exact=True)
        )
        expect(row.get_by_role("cell")).to_have_text(expected)

    for label, text in (
        ("商品", PRODUCT),
        ("結果", "サーバーエラー（HTTP 502）"),
        ("操作", "GET /items"),
        ("リクエストID", REQUEST_ID),
        ("所属（利用プロジェクト）", PROJECT_NAME),
        ("環境", "本番"),
    ):
        check(label, text)
    expect(summary).not_to_contain_text(NEIGHBOR)
    response_time = summary.get_by_role("row").filter(
        has=page.get_by_role("rowheader", name="応答", exact=True)
    )
    expect(response_time).to_contain_text("15:42:01 JST")
    expect(response_time).to_contain_text("2026-12-01 06:42:01.280 UTC")
    form = (
        page.locator(".personal-log-inquiry")
        .get_by_role("heading", name="この呼び出しについて問い合わせる", exact=True)
        .locator("xpath=..")
    )
    expect(form.get_by_text("送信先：運営", exact=True)).to_be_visible()
    expect(form.locator("p.mono")).to_contain_text(REQUEST_ID)
    expect(form.get_by_text("このリクエストIDを添えて送信します。", exact=True)).to_be_visible()
    expect(form.get_by_role("button", name="問い合わせを送信", exact=True)).to_be_enabled()
    note = form.get_by_label("問い合わせ内容")
    tab_to(page, note)
    expect(note).to_be_focused()
    expect(note).to_have_value("")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    left, right = summary.bounding_box(), form.bounding_box()
    assert left and right
    if width == 390:
        assert left["y"] + left["height"] <= right["y"]
    else:
        assert left["x"] + left["width"] <= right["x"]
    assert writes == []
    assert api.get("/api/inquiries", headers=user).raise_for_status().json() == []
    record_chapter_scene(request.node, page, note)
    assert writes == []

    endpoint = "**/api/inquiries"
    draft = "この呼び出しの結果を確認してください"
    sent_body = f"リクエストID　{REQUEST_ID}\n{draft}"
    sent_panel = form.get_by_role("region", name="送信済みの問い合わせ", exact=True)
    submit = form.get_by_role("button", name="問い合わせを送信", exact=True)

    def reject_once(route: Route) -> None:
        if route.request.method == "POST":
            route.fulfill(status=503, json={"detail": "一時的に受付できません"})
        else:
            route.continue_()

    def is_submission(response: Response) -> bool:
        return response.request.method == "POST" and urlsplit(response.url).path == "/api/inquiries"

    note.fill(draft)
    page.route(endpoint, reject_once)
    try:
        with page.expect_response(is_submission) as failed:
            submit.press("Enter")
        assert failed.value.status == 503
        expect(form.get_by_role("alert")).to_be_visible()
        expect(note).to_have_value(draft)
        expect(sent_panel).to_have_count(0)
        expect(form.get_by_text("受付番号", exact=False)).to_have_count(0)
        assert api.get("/api/inquiries", headers=user).raise_for_status().json() == []
    finally:
        page.unroute(endpoint, reject_once)

    with page.expect_response(is_submission) as accepted:
        submit.press("Enter")
    assert accepted.value.status == 201
    record = accepted.value.json()
    receipt = record["inquiry_id"]
    assert receipt and receipt != REQUEST_ID
    assert len(writes) == 2
    first, second = (out.post_data_json for out in writes)
    assert first == second and second["question"] == record["question"] == sent_body
    assert second["inquiry_id"].replace("-", "") == receipt.replace("-", "")
    confirmation = form.get_by_text("受付番号 " + receipt, exact=True)
    expect(confirmation).to_have_attribute("role", "status")
    expect(confirmation).to_be_visible()
    expect(sent_panel.get_by_text(draft, exact=True)).to_be_visible()
    check("リクエストID", REQUEST_ID)
    check("所属（利用プロジェクト）", PROJECT_NAME)
    expect(summary).not_to_contain_text(NEIGHBOR)
    records = api.get("/api/inquiries", headers=user).raise_for_status().json()
    assert [(row["inquiry_id"], row["question"]) for row in records] == [(receipt, sent_body)]
    capture_scene(request.node, page, 442, 21, "consumer", form)
