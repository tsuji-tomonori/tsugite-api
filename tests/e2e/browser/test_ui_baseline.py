"""合成データを使い、全登録画面・役割・表示条件を実ブラウザーで確認する。"""

import ast
import hashlib
import json
import os
import platform
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import Page, Route, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset
from tests.support.portal_server import ROOT, serve_portal

WIDTHS = (1440, 390)
HEIGHT = 900
QUESTION = "基準測定の問い合わせ"
PRODUCT = "基準測定用の商品"
INQUIRY = "43100000000000000000000000000001"
EMAIL = "baseline-lead@example.test"
PASSWORD = "SyntheticBaseline42!"
CODE = "913746"
SETUP_SECRET = "JBSWY3DPEHPK3PXP"
DENIED = "この画面を開く権限がありません"
UNKNOWN = "画面が見つかりません"
PHASES = {
    "signin": "継手APIにログイン",
    "new_password": "初回パスワードの変更",
    "setup": "認証アプリの登録",
    "finish_setup": "登録の完了",
    "mfa": "本人確認",
    "forgot": "パスワードの再設定",
    "confirm_reset": "新しいパスワードの設定",
}
ACTORS = {
    "consumer": "利用チーム",
    "provider": "提供チーム",
    "leader": None,
    "admin": "管理者",
    "auditor": "監査担当",
}


@dataclass(frozen=True)
class ScreenCase:
    role: str
    path: str
    heading: str
    body: str = ""


def registered_routes(root: Path = ROOT) -> set[str]:
    """登録ソースから検証対象の画面を独立に取り出す。"""
    routes = []
    for file in (root / "packages/frontend/src/web_app/pages").rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "Screen"
            ):
                arg = next((item.value for item in node.keywords if item.arg == "path"), None)
                path = ast.literal_eval(node.args[0] if arg is None else arg)
                assert isinstance(path, str), file.name
                routes.append(path)
    assert len(routes) == len(set(routes)), "画面のルートが重複しています"
    return set(routes)


def require_registry(actual: set[str], expected: set[str]) -> None:
    """登録に対して未検証・廃止の画面を許可しない。"""
    assert actual == expected, (
        f"[ui-baseline-registration] 登録との差分 未試験={sorted(actual - expected)} 廃止={sorted(expected - actual)}"
    )


def registered_login_states() -> set[str]:
    """認証フォームの全画面状態と照合する。"""
    tree = ast.parse(
        (ROOT / "packages/frontend/src/web_app/components/login_views.py").read_text(encoding="utf-8")
    )
    states = [
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "STEPS" for target in node.targets)
    ]
    assert len(states) == 1
    return set(states[0])


def screen_cases(asset: str, product: str, log: str, person: str) -> dict[str, ScreenCase]:
    """画面URLと見出しを固定し、詳細画面には合成の実レコードを渡す。"""
    ordinary = {
        "home": "ホーム",
        "catalog": "APIカタログ",
        "chat": "チャット",
        "guide": "使い方ガイド",
        "console": "APIクライアント",
        "console-history": "実行履歴",
        "dashboard": "利用状況",
        "keys": "APIキー",
        "keys/create": "APIキーを作成",
        "logs": "アクセスログ",
        "mine": "自分の申請",
        "notifications": "通知",
        "inquiries": "問い合わせ",
        "inquiries/create": "新しい問い合わせ",
        "profile": "自分のプロフィール",
    }
    return {
        **{route: ScreenCase("consumer", route, heading) for route, heading in ordinary.items()},
        "api/": ScreenCase("consumer", f"api/{product}", PRODUCT),
        "apply/": ScreenCase("consumer", f"apply/{product}", "利用申請"),
        "guide/": ScreenCase(
            "consumer", "guide/credential", "短期トークン・アプリ・無人ジョブのAPIキーを発行する"
        ),
        "console/": ScreenCase("consumer", f"console/{asset}", "APIクライアント"),
        "logs/": ScreenCase("consumer", f"logs/{log}", "アクセスログ詳細", log),
        "inventory": ScreenCase("provider", "inventory", "提供するAPI", PRODUCT),
        "register": ScreenCase("provider", "register", "APIを登録"),
        "edit/": ScreenCase("provider", f"edit/{product}", "掲載内容を編集"),
        "version-retirement/": ScreenCase(
            "provider", f"version-retirement/{asset}", "旧版の提供終了を予約"
        ),
        "inbox": ScreenCase("provider", "inbox", "届いた申請"),
        "managed-grants": ScreenCase("provider", "managed-grants", "利用権限の管理"),
        "alerts": ScreenCase("leader", "alerts", "アラート"),
        "alerts/create": ScreenCase("leader", "alerts/create", "利用件数のアラートを設定"),
        "audit": ScreenCase("auditor", "audit", "業務操作履歴"),
        "audit-logs": ScreenCase("auditor", "audit-logs", "監査履歴"),
        "audit-logs/": ScreenCase("auditor", f"audit-logs/{log}", "監査履歴詳細", log),
        "attributes/": ScreenCase(
            "admin", "attributes/baseline-kind", "基準属性の値一覧", "合成の属性値"
        ),
        "catalog-interest": ScreenCase("admin", "catalog-interest", "商品利用状況"),
        "departments": ScreenCase("admin", "departments", "部署一覧", "基準測定部"),
        "departments/": ScreenCase(
            "admin", "departments/detail/baseline-dept", "部署の詳細", "基準測定部"
        ),
        "departments/create": ScreenCase("admin", "departments/create", "部署の作成"),
        "departments/edit/": ScreenCase("admin", "departments/edit/baseline-dept", "部署の編集"),
        "departments/member/": ScreenCase("admin", "departments/member/baseline-dept", "部署の所属設定"),
        "departments/monitor/": ScreenCase(
            "admin", "departments/monitor/baseline-dept", "部署のモニタリング"
        ),
        "members": ScreenCase("admin", "members", "ユーザー管理"),
        "members/create": ScreenCase("admin", "members/create", "ユーザーを追加"),
        "members/manage/": ScreenCase("admin", f"members/manage/{person}", "ユーザーの管理"),
        "member-profile/": ScreenCase("admin", f"member-profile/{person}", "利用者のプロフィール"),
        "metadata": ScreenCase("admin", "metadata", "属性一覧"),
        "metadata/": ScreenCase("admin", "metadata/edit/baseline-kind", "メタデータ項目の設定"),
        "metrics": ScreenCase("admin", "metrics", "メトリクス"),
        "notifications/create": ScreenCase("admin", "notifications/create", "利用者に通知を送る"),
        "projects": ScreenCase("admin", "projects", "プロジェクト一覧"),
        "projects/": ScreenCase("admin", "projects/detail/finance", "プロジェクトの詳細"),
        "projects/create": ScreenCase("admin", "projects/create", "プロジェクトの作成"),
        "projects/edit/": ScreenCase("admin", "projects/edit/finance", "プロジェクトの編集"),
        "projects/member/": ScreenCase("admin", "projects/member/finance", "プロジェクトの所属設定"),
        "projects/monitor/": ScreenCase(
            "leader", "projects/monitor/finance", "プロジェクトのモニタリング"
        ),
        "tasks": ScreenCase("admin", "tasks", "タスクボード", QUESTION),
        "tasks/": ScreenCase("admin", f"tasks/INQ-{INQUIRY}", "タスク詳細", QUESTION),
        "workspace": ScreenCase("admin", "workspace", "部署一覧"),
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


def check_registry_addition_and_removal(tmp_path: Path) -> None:
    """登録実ファイルのコピーで画面追加と削除を一つずつ検出する。"""
    expected = set(screen_cases("asset", "product", "log", "person"))
    actual = registered_routes()
    require_registry(actual, expected)
    require_registry(registered_login_states(), set(PHASES))
    root = Path("packages/frontend/src/web_app/pages")
    for source in (ROOT / root).rglob("*.py"):
        destination = tmp_path / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
    home = tmp_path / root / "discover/home.py"
    original = home.read_text(encoding="utf-8")
    home.write_text("SCREENS = ()\n", encoding="utf-8")
    with pytest.raises(AssertionError, match=r"廃止=\['home'\]"):
        require_registry(registered_routes(tmp_path), expected)
    extra = original[original.index("SCREENS =") :].replace("SCREENS = (", "SCREENS += (", 1)
    extra = extra.replace('        "home",', '        "unregistered-mutant",')
    assert extra.count('"unregistered-mutant"') == 1
    home.write_text(original + "\n" + extra, encoding="utf-8")
    with pytest.raises(AssertionError, match=r"未試験=\['unregistered-mutant'\]"):
        require_registry(registered_routes(tmp_path), expected)


def test_logged_in_route_baseline(
    local_portal, chromium, request: pytest.FixtureRequest, tmp_path: Path
):
    """56登録画面を5権限・2幅で開き、許可されない画面・操作数も確認する。"""
    check_registry_addition_and_removal(tmp_path)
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
    assert len(rows) == len(observed) == 112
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


def auth_photo(page: Page, key: str, width: int):
    """認証フォームの入力・QR画像・手動登録情報を撮影時に覆う。"""
    ready(page, PHASES[key])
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
