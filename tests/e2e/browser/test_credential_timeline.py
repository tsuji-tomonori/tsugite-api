"""APIキーの作成前に、期限と更新開始を読み取り専用の時間軸で確認する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate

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
