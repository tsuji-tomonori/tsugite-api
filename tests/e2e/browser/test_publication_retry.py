"""サンプル商品の接続確認が失敗した後、同じ公開申請を審査画面から再試行できることを確認する。"""

import re

from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_retry_publication_check_from_task(portal_session: PortalSession) -> None:
    """接続確認の502で同じ申請・理由を保ち、再試行で一版だけ公開して履歴に表示する。"""
    api, page, capture = portal_session
    owner, reader = (headers(api, role) for role in ("provider", "consumer"))
    item = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    path = "/api/apis/" + item["id"]
    submitted = (
        api.put(path + "/publication", params={"published": True}, headers=owner)
        .raise_for_status()
        .json()
    )
    endpoint = path + "/publication-decisions"
    open_portal(api, page, "管理者")
    navigate(page, "自分の対応待ち")
    pending = page.get_by_role("region", name="要対応", exact=True)
    card = pending.get_by_role("button", name=re.compile("公開承認依頼.*在庫"))
    card.click()
    detail = page.get_by_role("region", name="タスク詳細")
    reason = "検証環境の接続先と仕様を確認した"
    field = detail.get_by_label("判断理由")
    field.fill(reason)
    approve = detail.get_by_role("button", name="この段階を承認")
    alert = "接続先または接続権限を確認してください"

    def first_check_failed(route: Route) -> None:
        """隔離ブラウザーの最初の公開判断だけに、接続確認APIの502応答を返す。"""
        assert route.request.method == "POST"
        route.fulfill(status=502, json={"detail": alert})

    page.route("**" + endpoint, first_check_failed, times=1)
    with page.expect_response(lambda response: response.url.endswith(endpoint)) as failed:
        page.once("dialog", lambda dialog: dialog.accept())
        approve.press("Enter")
    assert failed.value.status == 502
    expect(detail.get_by_role("alert"), "[publication-retry-failed-check]").to_have_text(alert)
    expect(field).to_have_value(reason)
    expect(detail).to_contain_text(item["id"])
    held = api.get(path, headers=owner).raise_for_status().json()
    assert not held["published"] and not held["releases"]
    for key in ("id", "revision", "publication_stage", "publication_position"):
        assert held[key] == submitted[key]
    capture(page, "publication-check-failed", "接続確認の失敗と、再試行できる同じ申請・入力内容")

    with page.expect_response(lambda response: response.url.endswith(endpoint)) as retried:
        page.once("dialog", lambda dialog: dialog.accept())
        approve.press("Enter")
    winner = retried.value
    assert winner.ok and winner.request.post_data_json == failed.value.request.post_data_json
    assert winner.request.post_data_json["revision"] == submitted["revision"]
    assert winner.json()["published"]
    published = api.get(path, headers=reader).raise_for_status().json()
    assert [row["number"] for row in published["releases"]] == [1]
    expect(card).to_have_count(0)
    done = page.get_by_role("region", name="完了", exact=True)
    finished = done.get_by_role("button", name=re.compile("公開承認依頼.*在庫"))
    expect(finished).to_have_count(1)
    capture(page, "publication-check-retried", "再試行した公開申請が完了列に一件だけ表示")

    browser = page.context.browser
    assert browser is not None
    catalog = browser.new_page()
    try:
        open_portal(api, catalog, "利用チーム")
        navigate(catalog, "APIカタログ")
        catalog.get_by_role("link", name="在庫", exact=True).click()
        catalog.get_by_text("公開版の変更履歴", exact=True).click()
        history = catalog.get_by_role("table", name="公開版の変更履歴")
        expect(
            history.get_by_role("rowheader", name="第1版"), "[publication-retry-one-edition]"
        ).to_have_count(1)
        expect(history.get_by_role("row")).to_have_count(2)
        capture(catalog, "publication-check-one-release", "利用者が公開版の変更履歴で確認した第1版")
    finally:
        catalog.close()
