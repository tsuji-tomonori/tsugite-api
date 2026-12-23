"""APIキーの作成前に、期限と更新開始を読み取り専用の時間軸で確認する。"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, approved, headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene

__all__ = ["portal_session"]


def check_timeline(timeline: Locator, ttl: int, refresh: int) -> None:
    """入力を読むだけの時間軸に、更新開始と期限の位置を示す。"""
    items = timeline.get_by_role("listitem")
    expect(items).to_have_text(
        ["発行直後", f"{refresh}分後：更新できる", f"{ttl}分後：このトークンの期限"]
    )
    track = timeline.locator("progress")
    expect(track).to_be_visible()
    expect(track).to_have_attribute("max", str(ttl))
    expect(track).to_have_attribute("value", str(refresh))
    assert track.evaluate("track => track.position") == pytest.approx(refresh / ttl)


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅の明色表示")
        ),
        pytest.param(
            820, "dark", id="tablet-dark", marks=pytest.mark.case_detail("タブレット幅の暗色表示")
        ),
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("スマートフォン幅の明色表示")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("スマートフォン幅の暗色表示")
        ),
        pytest.param(
            320,
            "dark",
            id="compact-dark",
            marks=pytest.mark.case_detail("狭いスマートフォン幅の暗色表示"),
        ),
    ],
)
def test_bearer_validity_timeline(portal_session: PortalSession, width: int, mode: str) -> None:
    """短期Bearerの初期値・入力変更・上限を時間軸で区別し、確認だけでは発行しない。"""
    api, page, capture = portal_session
    provider = headers(api, "provider")
    product = (
        api.post("/api/apis", headers=provider, json={**FORM, "name": "期限上限15分の確認用API"})
        .raise_for_status()
        .json()
    )
    publish_asset(api, "/api/apis/" + product["id"], provider).raise_for_status()
    api.put(
        "/api/credential-limits/apis/" + product["id"], headers=provider, json={"max_minutes": 15}
    ).raise_for_status()

    writes = []
    page.on(
        "request",
        lambda request: (
            writes.append(urlsplit(request.url).path)
            if request.method != "GET"
            and urlsplit(request.url).path.startswith(("/api/keys", "/api/credentials"))
            else None
        ),
    )
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "APIキー")
    page.get_by_role("link", name="APIキーを作成", exact=True).click()
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/keys/create")
    page.get_by_label("発行先プロジェクト").select_option("finance")
    with page.expect_response("**/api/credentials/options?project=finance") as response:
        page.get_by_role("button", name="発行条件を確認").press("Enter")
    assert response.value.ok and response.value.json()["max_minutes"] == 60

    expect(page.get_by_label("認証方式", exact=True)).to_have_value("bearer")
    ttl = page.get_by_label("トークンの有効期限（分）")
    refresh = page.get_by_label("更新を開始できる経過時間（分）")
    expect(ttl).to_have_value("60")
    expect(refresh).to_have_value("45")
    timeline = page.get_by_role("region", name="トークンの時間軸")
    expect(timeline, "[token-validity-timeline]").to_be_visible()
    expect(timeline).to_contain_text("APIキー自体の失効とは別です。")
    expect(timeline).to_contain_text("次に取得すると、新しいトークンが発行されます。")
    check_timeline(timeline, 60, 45)
    capture(page, "token-timeline-default", "発行前の初期値と、更新開始・トークンの期限を区別する時間軸")

    refresh.fill("40")
    expect(refresh).to_be_focused()
    expect(timeline.get_by_text("40分後：更新できる"), "[token-timeline-live-input]").to_be_visible()
    check_timeline(timeline, 60, 40)
    ttl.fill("30")
    expect(timeline.locator("progress")).to_be_hidden()
    expect(timeline.get_by_role("status")).to_contain_text("更新開始")
    ttl.fill("61")
    expect(timeline.locator("progress")).to_be_hidden()
    expect(timeline.get_by_role("status")).to_contain_text("60分")
    expect(ttl).to_have_value("61")
    ttl.fill("30")
    refresh.fill("20")
    check_timeline(timeline, 30, 20)

    page.get_by_label("対象APIの選び方").select_option("selected")
    page.get_by_label("期限上限15分の確認用API", exact=True).check()
    expect(ttl).to_have_attribute("max", "15")
    expect(ttl).to_have_value("30")
    expect(refresh).to_have_value("20")
    expect(timeline.locator("progress"), "[token-timeline-scope-cap]").to_be_hidden()
    expect(timeline.get_by_role("status")).to_contain_text("15分")
    capture(page, "token-timeline-over-cap", "対象APIの上限変更で入力を保持し、範囲外の図は表示しない")

    ttl.fill("15")
    refresh.fill("15")
    expect(refresh).to_be_focused()
    check_timeline(timeline, 15, 15)
    refresh.press("ArrowDown")
    expect(refresh).to_be_focused()
    check_timeline(timeline, 15, 14)
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(page, "token-timeline-upper-limit", "上限15分で、キーボード操作に合わせて更新位置を示す")

    ttl.fill("")
    expect(timeline.locator("progress")).to_be_hidden()
    expect(timeline.get_by_role("status")).to_contain_text("分単位の整数")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert page.locator("#credential-value-secret, #credential-value-token").count() == 0
    page.get_by_role("link", name="キャンセル", exact=True).press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/keys")
    assert not writes


PRE_ISSUE_VIEWS = [
    pytest.param(
        width, theme, id=f"{key}-{theme}", marks=pytest.mark.case_detail(f"{size}の{color}表示")
    )
    for key, width, size in (
        ("mobile", 390, "スマートフォン幅"),
        ("standard", 1280, "標準幅"),
        ("wide", 1440, "デスクトップ幅"),
    )
    for theme, color in (("light", "明色"), ("dark", "暗色"))
]


@pytest.mark.parametrize(("width", "theme"), PRE_ISSUE_VIEWS)
def test_bearer_demo_refresh_before_issue(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """短期Bearerの期限を60分に保ち、更新開始だけ30分に変更して発行せずに戻る。"""
    api, page, capture = portal_session
    provider, consumer = (headers(api, role) for role in ("provider", "consumer"))
    asset, _, _ = approved(api, provider, consumer)
    keys_before = api.get("/api/keys", headers=consumer).raise_for_status().json()
    assert keys_before == []
    credential_writes: list[tuple[str, str]] = []

    def no_credential_write(route: Route) -> None:
        method = route.request.method
        if method == "GET":
            route.continue_()
        else:
            credential_writes.append((method, urlsplit(route.request.url).path))
            route.abort()

    page.route(re.compile(r"/api/(?:credentials|keys|auth/token)(?:[/?]|$)"), no_credential_write)
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "APIキー")
    page.get_by_role("link", name="APIキーを作成", exact=True).press("Enter")
    base_url = str(api.base_url).rstrip("/")
    expect(page).to_have_url(base_url + "/#/keys/create")
    project = page.get_by_label("発行先プロジェクト", exact=True)
    project.select_option("finance")
    with page.expect_response("**/api/credentials/options?project=finance") as prepared:
        page.get_by_role("button", name="発行条件を確認", exact=True).press("Enter")
    assert prepared.value.request.method == "GET" and prepared.value.ok
    options = prepared.value.json()
    assert ("在庫", 60) == next(
        (row["name"], row["max_minutes"]) for row in options["assets"] if row["id"] == asset
    )
    assert options["max_minutes"] == 60

    key_name = page.get_by_label("APIキーの名前", exact=True)
    key_name.fill("棚卸し照会（合成）")
    expect(page.get_by_label("認証方式", exact=True)).to_have_value("bearer")
    expect(page.get_by_label("APIキーの所有者", exact=True)).to_have_value("personal")
    page.get_by_label("対象APIの選び方", exact=True).select_option("selected")
    target = page.locator("#cred-api-list").get_by_label("在庫", exact=True)
    target.check()
    expect(target).to_be_checked()
    expect(project).to_have_value("finance")
    expect(key_name).to_have_value("棚卸し照会（合成）")

    ttl = page.get_by_label("トークンの有効期限（分）")
    refresh = page.get_by_label("更新を開始できる経過時間（分）")
    timeline = page.get_by_role("region", name="トークンの時間軸")
    expect(ttl).to_have_value("60")
    expect(refresh).to_have_value("45")
    check_timeline(timeline, 60, 45)
    for _ in range(15):
        refresh.press("ArrowDown")
    expect(refresh).to_be_focused()
    expect(refresh).to_have_value("30")
    expect(ttl).to_have_value("60")
    check_timeline(timeline, 60, 30)
    change = timeline.get_by_text("30分後：更新できる", exact=True)
    expect(change).to_be_visible()
    expect(page.get_by_role("button", name="APIキーを発行", exact=True)).to_be_visible()
    expect(page.locator('[id^="credential-value-"]')).to_have_count(0)
    expect(page.get_by_text("発行したAPIキー", exact=True)).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert not credential_writes

    capture_scene(request.node, page, 440, 4, "consumer", change)
    capture(page, "bearer-refresh-before-issue", "有効60分のまま更新開始30分を表示。まだ発行しない。")
    page.get_by_role("link", name="キャンセル", exact=True).press("Enter")
    expect(page).to_have_url(base_url + "/#/keys")
    expect(page.locator('[id^="credential-value-"]')).to_have_count(0)
    assert not credential_writes
    assert api.get("/api/keys", headers=consumer).raise_for_status().json() == keys_before


APP_VIEWS = [
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("390pxの明色で本人アプリの操作を確認する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("390pxの暗色で本人アプリの操作を確認する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("1280pxの明色で本人アプリの操作を確認する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("1280pxの暗色で本人アプリの操作を確認する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("1440pxの明色で本人アプリの操作を確認する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("1440pxの暗色で本人アプリの操作を確認する。"),
    ),
]


@pytest.mark.parametrize(("width", "theme"), APP_VIEWS)
def test_personal_app_demo_scope_before_issue(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """本人アプリの同一商品で、一覧と商品別照会だけを選択し、発行せずに戻る。"""
    api, page, capture = portal_session
    provider, consumer = (headers(api, role) for role in ("provider", "consumer"))
    paths = ("/items", "/items/{sku}", "/warehouses", "/low-stock", "/stock-total")
    response = {"200": {"description": "成功"}}
    spec = {
        "openapi": "3.0.3",
        "info": {"title": "合成倉庫在庫", "version": "1.0"},
        "paths": {
            path: {
                "get": {
                    "responses": response,
                    **(
                        {
                            "parameters": [
                                {
                                    "name": "sku",
                                    "in": "path",
                                    "required": True,
                                    "schema": {"type": "string"},
                                    "example": "SKU-01",
                                }
                            ]
                        }
                        if path == "/items/{sku}"
                        else {}
                    ),
                }
            }
            for path in paths
        },
    }
    product = (
        api.post(
            "/api/apis",
            headers=provider,
            json={
                **FORM,
                "name": "合成倉庫在庫",
                "targets": {"production": "sample-production"},
                "spec": spec,
            },
        )
        .raise_for_status()
        .json()
    )
    product_url = "/api/apis/" + product["id"]
    publish_asset(api, product_url, provider).raise_for_status()
    assert api.get(product_url, headers=consumer).raise_for_status().json()["environments"] == [
        "production"
    ]
    grant = (
        api.post(
            product_url + "/requests",
            headers=consumer,
            json={"environment": "production", "project": "finance", "reason": "棚卸し確認"},
        )
        .raise_for_status()
        .json()
    )
    assert grant["environment"] == "production"
    granted = (
        api.post(
            "/api/requests/" + grant["id"],
            headers=provider,
            json={"action": "approve", "revision": grant["revision"], "reason": "検証用の合成利用権"},
        )
        .raise_for_status()
        .json()
    )
    assert (granted["id"], granted["status"]) == (grant["id"], "approved")
    keys_before = api.get("/api/keys", headers=consumer).raise_for_status().json()
    assert not keys_before
    writes: list[tuple[str, str]] = []
    page.on(
        "request",
        lambda req: (
            writes.append((req.method, urlsplit(req.url).path))
            if req.method != "GET"
            and re.match(r"/api/(?:credentials|keys|auth/token)(?:/|$)", urlsplit(req.url).path)
            else None
        ),
    )
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "APIキー")
    page.get_by_role("link", name="APIキーを作成", exact=True).press("Enter")
    page.get_by_label("発行先プロジェクト", exact=True).select_option("finance")
    with page.expect_response("**/api/credentials/options?project=finance") as options:
        page.get_by_role("button", name="発行条件を確認", exact=True).press("Enter")
    rows = options.value.json()["assets"]
    assert options.value.ok and set(
        next(row["operations"] for row in rows if row["id"] == product["id"])
    ) == {"GET " + p for p in paths}
    page.get_by_label("APIキーの名前", exact=True).fill("棚卸しビューア（合成）")
    mode = page.get_by_label("認証方式", exact=True)
    mode.select_option("app")
    expect(mode).to_have_value("app")
    expect(page.get_by_label("APIキーの所有者", exact=True)).to_have_value("personal")
    page.get_by_label("対象APIの選び方", exact=True).select_option("selected")
    item = page.locator("#cred-api-list").get_by_label("合成倉庫在庫", exact=True)
    item.check()
    page.get_by_label("合成倉庫在庫で許可する操作", exact=True).select_option("selected")
    operations = [page.get_by_role("checkbox", name="GET " + path, exact=True) for path in paths]
    operations[0].press("Space")
    expect(operations[0]).to_be_checked()
    for operation in operations[1:]:
        expect(operation).to_be_visible()
        expect(operation).not_to_be_checked()
    assert not writes
    assert page.locator('[id^="credential-value-"]').count() == 0
    capture_scene(request.node, page, 440, 11.5, "consumer", mode)
    capture(page, "personal-app-before-issue", "本人アプリで同じ商品と一覧の操作を選ぶ。発行前。")
    operations[1].press("Space")
    expect(operations[1]).to_be_focused()
    expect(operations[1]).to_be_checked()
    expect(operations[0]).to_be_checked()
    for operation in operations[2:]:
        expect(operation).not_to_be_checked()
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert not writes
    assert page.locator('[id^="credential-value-"]').count() == 0
    capture_scene(request.node, page, 440, 15.5, "consumer", operations[1].locator(".."))
    capture(
        page, "personal-app-operation-selection", "同じ商品の一覧と商品別照会だけを選んだ発行前の状態。"
    )
    page.get_by_role("link", name="キャンセル", exact=True).press("Enter")
    expect(page).to_have_url(re.compile("/#/keys$"))
    assert not writes
    assert api.get("/api/keys", headers=consumer).raise_for_status().json() == keys_before
