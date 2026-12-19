"""別タブで同じ公開申請を判断しても、掲載版と完了履歴を重複させない。"""

import re

import pytest
from playwright.sync_api import Page, Response, expect

from tests.e2e.browser.test_publication_policy_snapshot import submit_publication
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で競合を確認する。"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅の暗色で競合を確認する。")
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で競合を確認する。"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅の暗色で競合を確認する。")
        ),
    ],
)
def test_stale_publication_tab_keeps_one_release(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """先に承認したタブだけが成功し、古いタブは競合を案内して同じ第1版と一つの履歴を保つ。"""
    api, fixture_page, capture = portal_session
    owner, reader = (headers(api, role) for role in ("provider", "consumer"))
    name = "二つのタブで確認する在庫商品"
    path = submit_publication(api, owner, name, "stock-review-tabs")
    original = api.get(path, headers=owner).raise_for_status().json()
    assert original["publication_stage"] and not original["releases"]
    viewport = {"width": width, "height": 844}
    browser = fixture_page.context.browser
    assert browser is not None
    context = browser.new_context(viewport=viewport)
    winner, stale = context.new_page(), context.new_page()
    success = "公開申請の判断を記録しました"
    winner_reason = "先のタブで仕様と接続先を確認"
    stale_reason = "古いタブにだけ入力した理由"
    label = re.compile("公開承認依頼.*" + name)
    base = str(api.base_url).rstrip("/")

    def stage(page: Page, reason: str) -> None:
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        navigate(page, "自分の対応待ち")
        page.get_by_role("region", name="要対応", exact=True).get_by_role("button", name=label).click()
        detail = page.get_by_role("region", name="タスク詳細")
        expect(detail).to_contain_text(f"審査に使う改訂番号　{original['revision']}")
        detail.get_by_label("判断理由").fill(reason)

    def decide(page: Page) -> Response:
        page.once("dialog", lambda dialog: dialog.accept())
        with page.expect_response(
            lambda response: (
                response.request.method == "POST"
                and response.url == base + path + "/publication-decisions"
            )
        ) as decision:
            page.get_by_role("button", name="この段階を承認", exact=True).press("Enter")
        assert decision.value.request.post_data_json["revision"] == original["revision"]
        return decision.value

    try:
        open_portal(api, winner, "管理者")
        winner.get_by_label("表示モード").select_option(mode)
        stale.goto(base)
        stage(winner, winner_reason)
        stage(stale, stale_reason)
        capture(stale, "publication-stale-before", "別タブの承認前に同じ申請・改訂を開いた状態")
        first = decide(winner)
        assert first.ok and first.json()["published"]
        expect(winner.get_by_text(success, exact=True)).to_be_visible()
        published = api.get(path, headers=reader).raise_for_status().json()
        assert [edition["number"] for edition in published["releases"]] == [1]

        rejected = decide(stale)
        assert rejected.status == 409
        assert rejected.json()["detail"] == "公開申請が更新されました。再読み込みしてください"
        expect(stale).to_have_url(re.compile(r"/#/tasks(?:\?.*)?$"))
        expect(stale.get_by_role("region", name="タスク詳細")).to_have_count(0)
        expect(stale.locator(".notice").get_by_role("alert")).to_contain_text(
            "最新のタスクを表示しました。"
        )
        expect(stale.get_by_text(success, exact=True)).to_have_count(0)
        expect(stale.get_by_role("button", name="この段階を承認", exact=True)).to_have_count(0)
        done = stale.get_by_role("region", name="完了", exact=True).get_by_role("button", name=label)
        expect(done).to_have_count(1)
        capture(stale, "publication-stale-refreshed", "古い改訂を拒否し先の判断だけが完了列に表示")
        done.click()
        history = stale.get_by_role("region", name="タスク詳細")
        expect(history).to_contain_text(winner_reason)
        expect(history).not_to_contain_text(stale_reason)
        after = api.get(path, headers=reader).raise_for_status().json()
        assert after["published"] and after["revision"] == published["revision"]
        assert after["releases"] == published["releases"]
        capture(stale, "publication-stale-history", "最初の承認理由だけが記録された一つの判断履歴")
    finally:
        context.close()
