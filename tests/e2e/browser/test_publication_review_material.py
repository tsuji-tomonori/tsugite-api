"""公開審査に、対象改訂と一致する定義版・提供環境を表示する。"""

import re

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, SPEC, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で資料を確認する。"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅の暗色で資料を確認する。")
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で資料を確認する。"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅の暗色で資料を確認する。")
        ),
    ],
)
def test_publication_task_shows_only_matching_review_material(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """同じ版を審査資料として示し、提供者が別版に更新した場合は旧タスクに混ぜない。"""
    api, page, capture = portal_session
    owner = headers(api, "provider")
    products = []
    for name, slug in (("公開資料の確認", "review-material"), ("改訂が異なる資料", "revised-material")):
        form = {**FORM, "name": name, "slug": slug}
        item = api.post("/api/apis", headers=owner, json=form).raise_for_status().json()
        path = f"/api/apis/{item['id']}"
        pending = (
            api.put(path + "/publication", headers=owner, params={"published": True})
            .raise_for_status()
            .json()
        )
        products.append((form, path, pending["revision"]))

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "自分の対応待ち")
    pending = page.get_by_role("region", name="要対応", exact=True)
    detail = page.get_by_role("region", name="タスク詳細")
    pending.get_by_role("button", name=re.compile("公開承認依頼.*公開資料の確認")).click()
    expect(detail.get_by_text(f"審査に使う改訂番号　{products[0][2]}", exact=True)).to_be_visible()
    expect(detail.get_by_text("OpenAPIに記載されたAPI版　1.0", exact=True)).to_be_visible()
    expect(detail.get_by_text("公開対象の環境　検証、本番", exact=True)).to_be_visible()
    expect(detail.get_by_label("判断理由")).to_be_visible()
    capture(page, "review-material-matching", "同じ改訂の審査資料と判断理由")
    navigate(page, "自分の対応待ち")

    form, path, previous = products[1]
    targets = {"sandbox": "sample-sandbox"}
    spec = {**SPEC, "info": {**SPEC["info"], "version": "2.0.0"}}

    def revise_in_parallel(route: Route) -> None:
        """審査一覧を開いた後の、提供者による正規の編集と再申請を再現する。"""
        api.put(
            path,
            headers=owner,
            params={"revision": previous},
            json={**form, "spec": spec, "targets": targets},
        ).raise_for_status()
        current = (
            api.put(path + "/publication", headers=owner, params={"published": True})
            .raise_for_status()
            .json()
        )
        assert current["revision"] > previous
        route.continue_()

    page.route("**" + path, revise_in_parallel, times=1)
    with page.expect_response("**" + path) as material:
        pending.get_by_role("button", name=re.compile("公開承認依頼.*改訂が異なる資料")).click()
    assert material.value.ok and material.value.json()["spec"]["info"]["version"] == "2.0.0"
    expect(
        detail.get_by_text("審査対象の改訂と現在の資料が一致しません。タスクを読み直してください。")
    ).to_be_visible()
    expect(detail.get_by_text("OpenAPIに記載されたAPI版", exact=False)).to_have_count(0)
    expect(detail.get_by_text("公開対象の環境", exact=False)).to_have_count(0)
    expect(detail.get_by_text("API仕様と操作一覧", exact=True)).to_have_count(0)
    capture(page, "review-material-stale", "新しい定義を前の改訂の資料として表示しない")
