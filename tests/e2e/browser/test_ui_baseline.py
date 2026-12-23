"""合成データを使い、全登録画面・役割・表示条件を実ブラウザーで確認する。"""

import hashlib
import json
import os
import platform
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import Page, Route, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset
from tests.support.portal_server import ROOT, serve_portal
from tests.support.screen_baseline import (
    INQUIRY,
    PHASES,
    PRODUCT,
    QUESTION,
    registered_login_states,
    registered_routes,
    require_registry,
    screen_cases,
)
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

WIDTHS = (1440, 390)
HEIGHT = 900
EMAIL = "baseline-lead@example.test"
PASSWORD = "SyntheticBaseline42!"
CODE = "913746"
SETUP_SECRET = "JBSWY3DPEHPK3PXP"
DENIED = "この画面を開く権限がありません"
UNKNOWN = "画面が見つかりません"
ACTORS = {
    "consumer": "利用チーム",
    "provider": "提供チーム",
    "leader": None,
    "admin": "管理者",
    "auditor": "監査担当",
}


@pytest.fixture
def local_portal(tmp_path: Path):
    """SQLiteと実際のビルド済みポータルをループバックに起動する。"""
    env = {
        **os.environ,
        "TSUGITE_DEMO": "1",
        "DATABASE_URL": "sqlite:///" + str(tmp_path / "baseline.db"),
    }
    with (tmp_path / "server.log").open("w") as log, serve_portal(env, log=log) as origin:
        with httpx.Client(base_url=origin, trust_env=False) as api:
            yield origin, api


def make_fixtures(api):
    """役割・組織・公開商品・アクセス記録・問い合わせを実APIで合成する。"""
    principals = {role: headers(api, role) for role in ACTORS if role != "leader"}
    admin, provider, consumer = (principals[role] for role in ("admin", "provider", "consumer"))
    api.put(
        "/api/workspace/units/baseline-dept",
        headers=admin,
        json={
            "kind": "department",
            "name": "基準測定部",
        },
    ).raise_for_status()
    person = (
        api.post(
            "/api/members",
            headers=admin,
            json={
                "full_name": "基準 試験",
                "email": EMAIL,
                "role": "consumer",
                "project": "finance",
            },
        )
        .raise_for_status()
        .json()["subject"]
    )
    for unit in ("baseline-dept", "finance"):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={
                "subject": person,
                "unit_id": unit,
                "leader": True,
            },
        ).raise_for_status()
    principals["leader"] = headers(api, EMAIL)
    api.put(
        "/api/workspace/metadata/baseline-kind",
        headers=admin,
        json={
            "label": "基準属性",
            "public_values": True,
        },
    ).raise_for_status()
    api.put(
        "/api/workspace/units/baseline-value",
        headers=admin,
        json={
            "kind": "baseline-kind",
            "name": "合成の属性値",
        },
    ).raise_for_status()
    with httpx.Client(base_url=str(api.base_url).rstrip("/") + "/api/", trust_env=False) as market:
        seed(market, 1)
    asset, _, invocation = approved(api, provider, consumer)
    log = (
        api.get(invocation, headers=invocation_headers(api, consumer))
        .raise_for_status()
        .headers["x-request-id"]
    )
    product = (
        api.post(
            "/api/apis",
            headers=provider,
            json={
                **FORM,
                "name": PRODUCT,
                "slug": "baseline-application",
            },
        )
        .raise_for_status()
        .json()["id"]
    )
    publish_asset(api, "/api/apis/" + product, provider, admin).raise_for_status()
    api.post(
        "/api/inquiries",
        headers=consumer,
        json={
            "inquiry_id": INQUIRY,
            "question": QUESTION,
        },
    ).raise_for_status()
    # 明示的に共有された問い合わせを管理者が提供元担当へ割り当てる。
    receipt = (
        api.post(
            "/api/provider-inquiries",
            headers=consumer,
            json={
                "inquiry_id": "43100000000000000000000000000002",
                "asset_id": product,
                "title": QUESTION,
                "question": "合成の問い合わせ本文",
                "share_with_provider": True,
            },
        )
        .raise_for_status()
        .json()
    )
    api.put(
        f"/api/provider-inquiries/{receipt['inquiry_id']}/assignment",
        headers=admin,
        json={"revision": receipt["revision"], "assignee": "provider"},
    ).raise_for_status()
    users = {
        role: api.get("/api/me", headers=token).raise_for_status().json()
        for role, token in principals.items()
    }
    assert users["leader"]["subject"] == person and set(users["leader"]["leads"]) >= {
        "baseline-dept",
        "finance",
    }
    assert users["admin"]["admin"] and users["auditor"]["auditor"]
    assert users["provider"]["projects"] == ["supply"] and users["consumer"]["projects"] == ["finance"]
    return users, screen_cases(asset, product, log, person)


def output_root() -> Path:
    """撮影結果の専用ディレクトリを用意する。"""
    path = Path(os.getenv("TSUGITE_BASELINE_OUTPUT", ROOT / "artifacts/screenshots/ui-baseline"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def digest(path: Path) -> str:
    """内容をSHA256で同定する。"""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def provenance(browser) -> dict[str, str]:
    """製品とテスト、計測環境を区別して記録する。"""

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    return {
        "source_sha": git("rev-parse", "HEAD"),
        "source_tree": git("rev-parse", "HEAD^{tree}"),
        "case_sha256": digest(Path(__file__)),
        "dist_entry_sha256": digest(ROOT / "packages/frontend/dist/app.py"),
        "dist_style_sha256": digest(ROOT / "packages/frontend/dist/ui.css"),
        "dependency_lock_sha256": digest(ROOT / "uv.lock"),
        "browser": "Chromium " + browser.version,
        "python": platform.python_version(),
        "database": "SQLite; 合成データ",
        "scheme": "light",
    }


def report(name: str, payload) -> None:
    """結果を機械的に再照合できる形で保存する。"""
    (output_root() / (name + ".json")).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def record_photos(request: pytest.FixtureRequest, rows: list[dict]) -> None:
    """CIの受入証跡に、役割・画面幅付きの画像の参照を登録する。"""
    artifacts = (ROOT / "artifacts").resolve()
    for row in rows:
        path = (output_root() / row["image"]).resolve()
        if not path.is_relative_to(artifacts / "screenshots"):
            continue
        title = row.get("heading", row.get("to", ""))
        label = f"{row.get('role', '認証前')}・{title}・{row['width']}px"
        request.node.user_properties.append(("screenshot", f"{path.relative_to(artifacts)}|{label}"))


def ready(page: Page, title: str) -> None:
    """通信後の実画面に所定の見出しが表示されるまで待つ。"""
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true", timeout=30000)
    expect(page.get_by_role("heading", name=title, level=1, exact=True)).to_be_visible(timeout=15000)


def visit(page: Page, origin: str, path: str, title: str) -> None:
    """実APIからの本人照会後にルートの描画を確認する。"""
    target = "#/" + path
    if urlsplit(page.url).fragment != target[1:]:
        with page.expect_response(origin + "/api/me", timeout=30000) as response:
            page.evaluate("hash => { window.location.hash = hash; }", target)
        assert response.value.status == 200, path
    ready(page, title)


def login(page: Page, origin: str, role: str, user) -> None:
    """合成ログインを通し、実APIが返す主体を比較する。"""
    page.goto(origin)
    label = ACTORS[role]
    if label is None:
        page.get_by_text("追加したユーザーでログイン", exact=True).click()
        page.get_by_label("登録メールアドレス").fill(EMAIL)
        label = "このユーザーでログイン"
    with page.expect_response(origin + "/api/me", timeout=30000) as response:
        page.get_by_role("button", name=label, exact=True).click(timeout=30000)
    assert response.value.json()["subject"] == user["subject"]
    ready(page, "ホーム")


def dimensions(page: Page, width: int):
    """実際の表示幅と横溢れの有無を計測する。"""
    page.evaluate("document.fonts.ready")
    page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    values = page.evaluate(
        "({width:innerWidth,height:innerHeight,document_width:document.documentElement.scrollWidth})"
    )
    assert (values["width"], values["height"]) == (width, HEIGHT)
    return values


def photo(page: Page, name: str, *, mask=None):
    """実画面を撮影し、内容の差し替えを検知できるようにする。"""
    path = output_root() / f"{name}.png"
    data = page.screenshot(path=path, full_page=True, animations="disabled", mask=mask)
    return {"image": path.name, "image_sha256": hashlib.sha256(data).hexdigest()}


def open_context(browser, width: int):
    """指定画面幅で実際に初期描画する別コンテキストを作成する。"""
    return browser.new_context(
        viewport={"width": width, "height": HEIGHT}, color_scheme="light", locale="ja-JP"
    )


@pytest.fixture
def chromium():
    """CI固定のChromiumかローカル指定のバイナリーを使用する。"""
    with sync_playwright() as playwright:
        with playwright.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH") or None,
            args=["--no-zygote", "--disable-gpu"],
        ) as browser:
            yield browser


def home_samples(page: Page, width: int):
    """サインイン後のホームをキャッシュ消去後・再表示で各1回測る。"""
    cdp = page.context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.clearBrowserCache")
    result = []
    for cache in ("cold", "warm"):
        page.reload()
        ready(page, "ホーム")
        expect(page.locator(".content h1")).to_have_count(1)
        elapsed = page.evaluate("performance.now()")
        assert elapsed > 0
        result.append({"width": width, "height": HEIGHT, "cache": cache, "ready_ms": elapsed})
    cdp.detach()
    return result


def journey(page: Page, origin: str, role: str, width: int):
    """ホームから詳細画面へ行き、送信をせず実際の操作数を記録する。"""
    visit(page, origin, "home", "ホーム")
    content = page.locator(".content")
    actions = []
    if role == "consumer":
        content.get_by_role("link", name="APIカタログ", exact=True).click()
        actions.append("ホームからカタログを開く")
        ready(page, "APIカタログ")
        content.get_by_label("キーワードで検索").fill(PRODUCT)
        actions.append("キーワードを入力")

        def search_result(response) -> bool:
            url = urlsplit(response.url)
            return url.path == "/api/catalog-page" and parse_qs(url.query).get("q") == [PRODUCT]

        with page.expect_response(search_result) as response:
            content.get_by_role("button", name="検索", exact=True).click()
        assert response.value.ok
        actions.append("検索")
        content.get_by_role("link", name=PRODUCT, exact=True).click()
        actions.append("検索結果の商品を開く")
        ready(page, PRODUCT)
        content.get_by_role("link", name="利用申請へ進む", exact=True).click()
        actions.append("利用申請を開く")
        ready(page, "利用申請")
    else:
        content.get_by_role("link", name=re.compile(r"^要対応のタスク")).click()
        actions.append("要対応のタスクを開く")
        ready(page, "タスクボード")
        page.get_by_role("region", name="要対応", exact=True).get_by_role(
            "button", name=re.compile(QUESTION)
        ).click()
        actions.append("問い合わせの詳細を開く")
        ready(page, "タスク詳細")
        expect(page.get_by_role("region", name="タスク詳細")).to_contain_text(QUESTION)
    return {
        "role": role,
        "width": width,
        "height": HEIGHT,
        "from": "home",
        "to": "apply" if role == "consumer" else "inquiry-detail",
        "steps": actions,
        "actions": len(actions),
        "submitted": False,
        **photo(page, f"journey-{role}-{width}"),
    }


def test_logged_in_route_baseline(local_portal, chromium, request: pytest.FixtureRequest):
    """58登録画面を5権限・2幅で開き、許可されない画面・操作数も確認する。"""
    origin, api = local_portal
    users, cases = make_fixtures(api)
    require_registry(registered_routes(), set(cases))
    rows, denied, journeys, unknown = [], [], [], []
    timings = {role: [] for role in users}
    permissions = {
        role: {route: route in user["allowed_screens"] for route in sorted(cases)}
        for role, user in users.items()
    }
    for role, user in users.items():
        for width in WIDTHS:
            with open_context(chromium, width) as context:
                page = context.new_page()
                login(page, origin, role, user)
                timings[role].extend(home_samples(page, width))
                for route, case in sorted(cases.items()):
                    if case.role != role:
                        continue
                    assert permissions[role][route], (role, route)
                    visit(page, origin, case.path, case.heading)
                    expect(page.locator(".notice.error")).to_have_count(0)
                    if case.body:
                        expect(page.locator(".content")).to_contain_text(case.body)
                    slug = route.replace("/", "-").removesuffix("-")
                    if route.endswith("/"):
                        slug += "-detail"
                    rows.append(
                        {
                            "route": route,
                            "role": role,
                            "heading": case.heading,
                            **dimensions(page, width),
                            **photo(page, f"route-{slug}-{width}"),
                        }
                    )
                forbidden = "register" if role == "admin" else "members"
                assert not permissions[role][forbidden]
                case = cases[forbidden]
                visit(page, origin, case.path, DENIED)
                expect(page.get_by_role("heading", name=case.heading, exact=True)).to_have_count(0)
                denied.append(
                    {"role": role, "route": forbidden, "denied": True, **dimensions(page, width)}
                )
                if role == "consumer":
                    visit(page, origin, "unregistered-baseline", UNKNOWN)
                    unknown.append({"width": width, "heading": UNKNOWN})
                if role in {"consumer", "admin"}:
                    journeys.append(journey(page, origin, role, width))
    observed = {(row["route"], row["width"]) for row in rows}
    assert len(rows) == len(observed) == 116
    assert observed == {(route, width) for route in cases for width in WIDTHS}
    assert {(row["role"], row["width"]) for row in denied} == {
        (role, width) for role in users for width in WIDTHS
    }
    assert {row["width"] for row in unknown} == set(WIDTHS)
    assert len(journeys) == 4 and sum(map(len, timings.values())) == 20
    record_photos(request, rows + journeys)
    report(
        "routes",
        {
            "provenance": provenance(chromium),
            "routes": rows,
            "denied": denied,
            "home": timings,
            "journeys": journeys,
            "permissions": permissions,
            "unknown_routes": unknown,
        },
    )


def fake_auth(route: Route, *, first_challenge: str) -> None:
    """認証画面を遷移させるための架空の外部応答のみ返す。"""
    operation = route.request.headers["x-amz-target"].split(".")[-1]
    payload = route.request.post_data_json
    if operation == "InitiateAuth":
        route.fulfill(json={"ChallengeName": first_challenge, "Session": "synthetic-state"})
    elif operation == "RespondToAuthChallenge" and payload["ChallengeName"] == "NEW_PASSWORD_REQUIRED":
        route.fulfill(json={"ChallengeName": "MFA_SETUP", "Session": "synthetic-new"})
    elif operation == "RespondToAuthChallenge" and payload["ChallengeName"] == "MFA_SETUP":
        route.fulfill(status=400, json={"__type": "InvalidSessionException"})
    elif operation == "AssociateSoftwareToken":
        route.fulfill(json={"Session": "synthetic-setup", "SecretCode": SETUP_SECRET})
    elif operation == "VerifySoftwareToken":
        assert payload["UserCode"] == CODE
        route.fulfill(json={"Status": "SUCCESS", "Session": "synthetic-verified"})
    elif operation == "ForgotPassword":
        route.fulfill(json={})
    else:
        raise AssertionError(operation)


def enter_login(page: Page, submit: str = "ログイン") -> None:
    """合成情報を実フォームに入力し、状態に応じて送信する。"""
    if page.get_by_label("ユーザー名", exact=True).count():
        page.get_by_label("ユーザー名", exact=True).fill(EMAIL)
        page.get_by_label("パスワード", exact=True).fill(PASSWORD)
    else:
        page.get_by_label("新しいパスワード", exact=True).fill(PASSWORD)
        page.get_by_label("新しいパスワード（確認）", exact=True).fill(PASSWORD)
    page.get_by_role("button", name=submit, exact=True).click()


def check_auth_progress(page: Page, key: str, width: int) -> None:
    """現在の認証段階と配置を検証する。"""
    progress = page.get_by_role("region", name="認証手続きの進み具合", exact=True)
    current = {
        "new_password": "新しいパスワードを設定",
        "setup": "認証アプリで登録・確認",
        "finish_setup": "ログインを完了",
        "forgot": "確認コードを受け取る",
        "confirm_reset": "新しいパスワードを設定",
    }.get(key)
    if current:
        expect(progress.locator('[aria-current="step"]'), "[login-progress-current]").to_have_text(
            current
        )
        assert progress.get_by_role("listitem").count() == 2
        panel, form = progress.bounding_box(), page.locator(".auth-form").bounding_box()
        assert panel and form
        if width >= 781:
            assert panel["x"] + panel["width"] < form["x"]
        else:
            assert panel["y"] + panel["height"] <= form["y"]
    else:
        expect(progress, "[login-progress-standalone]").to_have_count(0)
    if key == "setup":
        height = 844 if width == 390 else HEIGHT
        page.set_viewport_size({"width": width, "height": height})
        try:
            qr = page.get_by_role("img", name="認証アプリ登録用のQRコード").bounding_box()
            code = page.get_by_label("確認コード", exact=True).bounding_box()
            assert qr and code and qr["y"] >= 0 and code["y"] + code["height"] <= height, (
                "[login-setup-inline] QRコードと確認欄を同じ表示範囲に置く"
            )
        finally:
            page.set_viewport_size({"width": width, "height": HEIGHT})


def auth_photo(page: Page, key: str, width: int):
    """認証フォームの入力・QR画像・手動登録情報を撮影時に覆う。"""
    ready(page, PHASES[key])
    check_auth_progress(page, key, width)
    masks = page.locator("input, .auth-qr, .auth-manual, .auth-key")
    assert masks.count() > 0 or key == "finish_setup"
    assert all(
        secret not in page.locator("body").inner_text()
        for secret in (PASSWORD, CODE, SETUP_SECRET, EMAIL)
    )
    return {
        "state": key,
        "heading": PHASES[key],
        "masked": True,
        **dimensions(page, width),
        **photo(page, f"auth-{key}-{width}", mask=[masks]),
    }


def test_login_progress_marks_current_step(local_portal, chromium, request: pytest.FixtureRequest):
    """初回パスワード変更は現在の段階だけを示し、通常ログインに戻ると段階を表示しない。"""
    origin, _ = local_portal
    with open_context(chromium, 390) as context:
        context.route(
            "**/api/config",
            lambda route: route.fulfill(
                json={"demo": False, "client_id": "portal", "identity_endpoint": origin + "/identity"}
            ),
        )
        context.route(
            origin + "/identity",
            lambda route: fake_auth(route, first_challenge="NEW_PASSWORD_REQUIRED"),
        )
        page = context.new_page()
        page.goto(origin)
        ready(page, PHASES["signin"])
        check_auth_progress(page, "signin", 390)
        enter_login(page)
        ready(page, PHASES["new_password"])
        check_auth_progress(page, "new_password", 390)
        mask = page.locator("input, .auth-qr, .auth-manual, .auth-key")
        shot = photo(page, "auth-progress-mobile", mask=[mask])
        record_photos(request, [{"width": 390, "heading": PHASES["new_password"], **shot}])
        page.get_by_role("button", name="ログインに戻る", exact=True).press("Enter")
        ready(page, PHASES["signin"])
        check_auth_progress(page, "signin", 390)


def test_login_route_baseline(local_portal, chromium, request: pytest.FixtureRequest):
    """認証の7状態を幅ごとに実画面で通し、認証情報は画像に入れない。"""
    origin, _ = local_portal
    require_registry(registered_login_states(), set(PHASES))
    rows = []
    for width in WIDTHS:
        for pipeline in ("initial", "mfa", "reset"):
            with open_context(chromium, width) as context:
                context.route(
                    "**/api/config",
                    lambda route: route.fulfill(
                        json={
                            "demo": False,
                            "client_id": "portal",
                            "identity_endpoint": origin + "/identity",
                        }
                    ),
                )
                first = "SOFTWARE_TOKEN_MFA" if pipeline == "mfa" else "NEW_PASSWORD_REQUIRED"
                context.route(
                    origin + "/identity", lambda route: fake_auth(route, first_challenge=first)
                )
                page = context.new_page()
                page.goto(origin)
                ready(page, PHASES["signin"])
                if pipeline == "initial":
                    rows.append(auth_photo(page, "signin", width))
                    enter_login(page)
                    rows.append(auth_photo(page, "new_password", width))
                    enter_login(page, "パスワードを設定")
                    expect(page.get_by_role("img", name="認証アプリ登録用のQRコード")).to_be_visible(
                        timeout=30000
                    )
                    rows.append(auth_photo(page, "setup", width))
                    page.get_by_label("確認コード", exact=True).fill(CODE)
                    page.get_by_role("button", name="登録してログイン", exact=True).click()
                    rows.append(auth_photo(page, "finish_setup", width))
                elif pipeline == "mfa":
                    enter_login(page)
                    rows.append(auth_photo(page, "mfa", width))
                else:
                    page.get_by_role("button", name="パスワードを忘れた方", exact=True).click()
                    rows.append(auth_photo(page, "forgot", width))
                    page.get_by_label("ユーザー名", exact=True).fill(EMAIL)
                    page.get_by_role("button", name="確認コードを送信", exact=True).click()
                    rows.append(auth_photo(page, "confirm_reset", width))
    assert len(rows) == 14
    assert {(r["state"], r["width"]) for r in rows} == {
        (state, width) for state in PHASES for width in WIDTHS
    }
    record_photos(request, rows)
    report(
        "login",
        {
            "provenance": provenance(chromium),
            "states": rows,
            "authentication": "画面は実物、外部の認証応答のみループバックで合成。",
            "redaction": "全認証フォームの入力、QR画像、手動登録の内容を撮影時にマスク。",
        },
    )


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390px・明色のログインと初回設定。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("390px・暗色のログインと初回設定。"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("1280px・明色のログインと初回設定。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("1280px・暗色のログインと初回設定。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440px・明色のログインと初回設定。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("1440px・暗色のログインと初回設定。"),
        ),
    ),
)
def test_chapter01_signin_and_initial_password(
    local_portal, chromium, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """空欄だけを撮影し、初回変更の送信契約を隔離した架空認証で照合する。"""
    origin, _ = local_portal
    assert (request.node.callspec.id, width, mode) in DEFAULT_CAPTURE_CASES
    operations: list[str] = []
    correct_replacement: list[bool] = []
    replacement = "DifferentSynthetic42!"

    def identity(route: Route) -> None:
        operation = route.request.headers["x-amz-target"].split(".")[-1]
        operations.append(operation)
        if operation == "InitiateAuth":
            route.fulfill(json={"ChallengeName": "NEW_PASSWORD_REQUIRED", "Session": "synthetic-state"})
        elif operation == "RespondToAuthChallenge":
            payload = route.request.post_data_json
            correct_replacement.append(
                payload.get("ChallengeName") == "NEW_PASSWORD_REQUIRED"
                and payload.get("Session") == "synthetic-state"
                and payload.get("ChallengeResponses", {}).get("NEW_PASSWORD") == replacement
            )
            # ここで外部境界を止める。MFA登録情報や利用可能なセッションを作らない。
            route.fulfill(status=400, json={"__type": "InvalidSessionException"})
        else:
            route.abort()

    with chromium.new_context(viewport={"width": width, "height": HEIGHT}, color_scheme=mode) as context:

        def only_local(route: Route) -> None:
            if route.request.url.startswith(origin + "/"):
                route.continue_()
            else:
                route.abort()

        context.route("**/*", only_local)
        context.route(
            "**/api/config",
            lambda route: route.fulfill(
                json={
                    "demo": False,
                    "client_id": "synthetic-portal",
                    "identity_endpoint": origin + "/identity",
                }
            ),
        )
        context.route(origin + "/identity", identity)
        page = context.new_page()
        page.add_init_script(f"localStorage.setItem('visual-mode', '{mode}');")
        page.goto(origin + "/#/home")
        ready(page, PHASES["signin"])
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        initial = page.get_by_role("button", name="ログイン", exact=True)
        user = page.get_by_label("ユーザー名", exact=True)
        password = page.get_by_label("パスワード", exact=True)
        blank_signin = not (user.input_value() or password.input_value())
        assert blank_signin, "ログイン欄の初期値を撮影できません"
        assert not operations
        capture_scene(request.node, page, 435, 0, "preauth", initial)
        capture_image(
            request.node, f"preauth-{width}-{mode}", page, "signin-empty", "空欄の認証前ログイン"
        )

        # 入力値は画面撮影前に DOM から消え、テストは値をログに書き出さない。
        user.fill(EMAIL)
        password.fill(PASSWORD)
        initial.press("Enter")
        ready(page, PHASES["new_password"])
        check_auth_progress(page, "new_password", width)
        new = page.get_by_label("新しいパスワード", exact=True)
        confirm = page.get_by_label("新しいパスワード（確認）", exact=True)
        blank_replacement = not (new.input_value() or confirm.input_value())
        assert blank_replacement, "初回設定欄の初期値を撮影できません"
        expect(page.locator(".auth-qr, .auth-manual, .auth-key, #login-code")).to_have_count(0)
        assert operations == ["InitiateAuth"]
        submit = page.get_by_role("button", name="パスワードを設定", exact=True)
        capture_scene(request.node, page, 435, 3, "preauth", submit)
        capture_image(
            request.node,
            f"preauth-{width}-{mode}",
            page,
            "initial-password-empty",
            "初回パスワード設定の空欄",
        )

        new.fill(replacement)
        confirm.fill(replacement)
        submit.press("Enter")
        expect(page.get_by_role("alert")).to_be_visible()
        assert operations == ["InitiateAuth", "RespondToAuthChallenge"]
        assert correct_replacement == [True]
        assert page.evaluate("window.portalSession.getItem('access') === null")
        request.node.user_properties.append(
            (
                "finding",
                "継手APIの認証前フォームだけを空欄で撮影。外部認証はループバックで合成し、"
                "招待メール、実Cognitoの成功やパスワード保存、認証アプリの登録は未検証。",
            )
        )
