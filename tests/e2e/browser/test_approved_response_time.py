"""承認済みAPIの応答本文・照合IDと、読み取りまでの所要時間を確認する。"""

import re

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭い明色の画面で成功・失敗の計測を確認する"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭い暗色の画面で成功・失敗の計測を確認する"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広い明色の画面で成功・失敗の計測を確認する"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広い暗色の画面で成功・失敗の計測を確認する"),
        ),
    ],
)
def test_approved_api_measures_response_body(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """承認済み操作の通信から本文を読むまでの時間を、成功と上流失敗の両方で表示する。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, actor) for actor in ("provider", "consumer"))
    _, _, invoke = approved(api, owner, consumer)
    page.set_viewport_size({"width": width, "height": 900})
    page.add_init_script("""
        (() => {
          const text = Response.prototype.text;
          Response.prototype.text = async function () {
            const value = await text.call(this);
            if (this.headers.has("x-test-delay-response-body")) {
              await new Promise(resolve => setTimeout(resolve, 300));
            }
            return value;
          };
        })();
    """)
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "APIカタログ")
    page.get_by_role("link", name="在庫", exact=True).click()
    docs = page.get_by_role("heading", level=2, name="API仕様", exact=True).locator("..")
    output = docs.locator('pre[aria-live="polite"]')
    submit = docs.get_by_role("button", name="短期認証で呼び出す", exact=True)
    calls: list[str] = []
    for status, state, css, trace, body in (
        (200, "成功", "http-success", "response-time-ok", "合成の応答本文"),
        (502, "失敗", "http-failure", "response-time-upstream-error", "合成の上流障害"),
    ):

        def respond(route: Route) -> None:
            calls.append(route.request.method)
            route.fulfill(
                status=status,
                headers={
                    "x-request-id": trace,
                    "x-test-delay-response-body": "true",
                    "content-type": "text/plain; charset=utf-8",
                },
                body=body,
            )

        respond_pattern = "**" + invoke
        page.route(respond_pattern, respond, times=1)
        with page.expect_response(lambda result: result.url.endswith(invoke)) as called:
            submit.click()
        assert called.value.status == status
        expect(output).to_contain_text(f"{state}　HTTP {status}")
        expect(output).to_contain_text(f"リクエストID　{trace}")
        expect(output).to_contain_text(body)
        expect(output).to_have_class(f"code {css}")
        duration = re.search(r"所要時間（ブラウザー計測）　([0-9]+\.[0-9]) ms", output.inner_text())
        assert duration and float(duration.group(1)) >= 250, (
            "[approved-api-measures-response-body] 通信後に遅れて届く本文までを計測する"
        )
        expect(submit).to_be_enabled()
        capture(page, trace, "HTTP応答と本文の読み取りまでの時間を確認")
    assert calls == ["GET", "GET"]

    def abort(route: Route) -> None:
        calls.append(route.request.method)
        route.abort("failed")

    page.route(respond_pattern, abort, times=1)
    submit.click()
    expect(output).to_contain_text("実行できませんでした。")
    expect(output).not_to_contain_text("所要時間（ブラウザー計測）")
    expect(output).not_to_contain_text("response-time-upstream-error")
    expect(submit).to_be_enabled()
    assert calls == ["GET", "GET", "GET"]
