"""手動リクエストの履歴が入力保存の選択と認証情報の境界を守るか確認する。"""

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("幅390pxの明色で、保存の有無と復元結果を照合する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("幅390pxの暗色で、保存の有無と復元結果を照合する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で、保存の有無と復元結果を照合する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で、保存の有無と復元結果を照合する。"),
        ),
    ),
)
def test_manual_history_preserves_only_opted_in_inputs(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """保存の選択はクエリと本文だけに適用し、復元時は送信も認証復元もしない。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "APIクライアント")
    page.get_by_role("button", name="URL直接入力", exact=True).click()
    endpoint = str(api.base_url).rstrip("/") + "/manual-history-fixture"
    auth_value = "Bearer synthetic-history-marker"
    outgoing: list[tuple[str, str | None, str, str | None]] = []

    def respond(route: Route) -> None:
        sent = route.request
        outgoing.append((sent.url, sent.all_headers().get("authorization"), sent.method, sent.post_data))
        if len(outgoing) == 3:
            route.fulfill(status=207, body="合成の再実行で受け取った新しい本文")
        else:
            route.fulfill(status=202, body="合成履歴の応答")

    page.route(endpoint + "?*", respond)
    for retain in (False, True):
        suffix = "保存する" if retain else "保存しない"
        query = "?marker=" + ("retain" if retain else "omit")
        payload = '{"marker":"' + ("retain" if retain else "omit") + '"}'
        page.get_by_label("HTTPメソッド", exact=True).select_option("POST")
        page.locator("#manual-url").fill(endpoint + query)
        page.locator("#manual-headers").fill("Authorization: " + auth_value)
        page.locator("#manual-body").fill(payload)
        page.locator("#manual-save-inputs").set_checked(retain)
        page.get_by_role("button", name="指定したURLに送信", exact=True).click()
        expect(page.locator("#manual-response")).to_contain_text("HTTP 202")
        assert len(outgoing) == (2 if retain else 1)
        assert outgoing[-1] == (endpoint + query, auth_value, "POST", payload)
        history_json = page.evaluate(
            """() => Object.keys(localStorage)
                .filter(key => key.startsWith("tsugite:") && key.endsWith(":calls"))
                .flatMap(key => JSON.parse(localStorage.getItem(key) || "[]"))"""
        )
        assert len(history_json) == (2 if retain else 1)
        entry = history_json[0]
        assert entry["status"] == 202 and entry["method"] == "POST"
        assert entry["url"] == (endpoint + query if retain else endpoint), (
            "[manual-history-query-opt-in]"
        )
        assert entry["draft"] == {"body": payload if retain else ""}, "[manual-history-body-opt-in]"
        assert auth_value not in str(history_json), "[manual-history-no-auth-header]"
        page.get_by_role("link", name="実行履歴を開く").click()
        page.get_by_role("link", name="入力画面に戻す").first.click()
        page.reload()
        expect(page.locator("#manual-url"), "[manual-history-query-opt-in]").to_have_value(
            endpoint + query if retain else endpoint
        )
        expect(page.locator("#manual-body"), "[manual-history-body-opt-in]").to_have_value(
            payload if retain else ""
        )
        expect(page.locator("#manual-key")).to_have_value("")
        expect(page.locator("#manual-headers")).to_have_value("")
        assert len(outgoing) == (2 if retain else 1), "[manual-history-no-send]"
        capture(page, "manual-history-" + str(retain).lower(), f"クエリと本文を{suffix}場合の復元結果")


    # 保存を選んだ履歴を復元しただけでは通信しない。本人の実行操作で新しい応答になる。
    send = page.get_by_role("button", name="指定したURLに送信", exact=True)
    with page.expect_response(endpoint + "?marker=retain") as rerun:
        send.press("Enter")
    assert rerun.value.status == 207
    result = page.locator("#manual-response")
    expect(result, "[manual-history-rerun-fresh]").to_contain_text("HTTP 207")
    expect(result, "[manual-history-rerun-fresh]").to_contain_text("合成の再実行で受け取った新しい本文")
    expect(result).not_to_contain_text("HTTP 202")
    assert outgoing == [
        (endpoint + "?marker=omit", auth_value, "POST", '{"marker":"omit"}'),
        (endpoint + "?marker=retain", auth_value, "POST", '{"marker":"retain"}'),
        (endpoint + "?marker=retain", None, "POST", '{"marker":"retain"}'),
    ], "[manual-history-rerun-one-no-original-auth]"
    capture(page, "manual-history-rerun", "明示した再実行で新しいHTTPステータスと本文を確認")
