"""提供者の公開申請から接続確認の失敗・復旧まで、同じ審査タスクを照合する。"""

import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Page, Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate, open_product_page
from tests.support.screenshots import capture_scene
from tests.support.video import detail as video_detail

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("狭幅の明色で復旧する。")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅の暗色で復旧する。")
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("幅1280pxの明色で復旧する。"),
        ),
        pytest.param(
            1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("幅1280pxの暗色で復旧する。")
        ),
        pytest.param(
            1440, "light", id="wide-light", marks=pytest.mark.case_detail("通常幅の明色で復旧する。")
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅の暗色で復旧する。")
        ),
    ],
)
def test_retry_publication_check_from_task(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """提供者が画面から申請し、審査者が接続確認の502から復旧して同じ商品を一度だけ公開する。"""
    api, page, capture = portal_session
    owner, reader, auditor = (headers(api, role) for role in ("provider", "consumer", "auditor"))
    item = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    path = "/api/apis/" + item["id"]
    browser = page.context.browser
    assert browser is not None
    viewport = {"width": width, "height": 844}
    href = "#/api/" + item["id"]
    provider = browser.new_page(viewport=viewport)
    try:
        open_portal(api, provider, "提供チーム")
        provider.get_by_label("表示モード").select_option(mode)
        expect(provider.locator("html")).to_have_attribute("data-mode", mode)
        navigate(provider, "提供するAPI")
        provider_link = provider.get_by_role("table", name="API一覧").get_by_role(
            "link", name="在庫", exact=True
        )
        expect(provider_link).to_have_attribute("href", href)
        provider_link.click()
        submit = provider.get_by_role("button", name="公開申請する", exact=True)
        expect(submit).to_be_visible()
        with provider.expect_response(
            lambda response: (
                response.request.method == "PUT" and urlsplit(response.url).path == path + "/publication"
            )
        ) as submission:
            submit.press("Enter")
        assert submission.value.ok
        assert parse_qs(urlsplit(submission.value.url).query).get("published") == ["true"]
        submitted = submission.value.json()
        assert submitted["id"] == item["id"] and submitted["publication_stage"]
        assert not submitted["published"]
        saved = api.get(path, headers=owner).raise_for_status().json()
        assert saved["id"] == submitted["id"] and saved["revision"] == submitted["revision"]
        assert not saved["published"] and not saved["releases"]
        expect(provider).to_have_url(re.compile(re.escape(href) + r"(?:\?|$)"))
        expect(provider.get_by_role("button", name="公開申請を取り下げる", exact=True)).to_be_visible()
        capture(provider, "publication-retry-submitted", "提供者が同じ商品の公開申請を送信した直後")
    finally:
        provider.close()
    endpoint = path + "/publication-decisions"
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "自分の対応待ち")
    pending = page.get_by_role("region", name="要対応", exact=True)
    card = pending.get_by_role("button", name=re.compile("公開承認依頼.*在庫"))
    card.click()
    expect(page).to_have_url(re.compile(r"#/tasks/REV-[^?]+"))
    task_path = urlsplit(page.url).fragment.removeprefix("/tasks/REV-")
    ticket, _, source = task_path.partition("/")
    assert ticket and source == "publication/" + item["id"]
    detail = page.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_text(re.compile("成功した結果はまだ記録されていません"))).to_be_visible()
    reason = "検証環境の接続先と仕様を確認した"
    field = detail.get_by_label("判断理由")
    field.fill(reason)
    approve = detail.get_by_role("button", name="この段階を承認")
    expect(field).to_have_value(reason)
    expect(approve).to_be_enabled()
    expect(detail).to_contain_text(item["id"])
    capture_scene(request.node, page, 446, 8, "admin", field)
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
    assert failed.value.request.post_data_json["revision"] == submitted["revision"]
    expect(detail.get_by_role("alert"), "[publication-retry-failed-check]").to_have_text(alert)
    expect(field).to_have_value(reason)
    expect(detail).to_contain_text(item["id"])
    held = api.get(path, headers=owner).raise_for_status().json()
    assert not held["published"] and not held["releases"]
    for key in ("id", "revision", "publication_stage", "publication_position"):
        assert held[key] == submitted[key]
    expect(approve).to_be_enabled()
    capture_scene(request.node, page, 446, 12, "admin", detail.get_by_role("alert"))
    audit = api.get("/api/audit", headers=auditor, params={"asset_id": item["id"]})
    before_retry = audit.raise_for_status().json()
    actions = {"publication.submit", "publication.approve", "publish"}
    assert [
        (entry["action"], entry["actor"]) for entry in before_retry if entry["action"] in actions
    ] == [("publication.submit", "provider")]
    capture(page, "publication-check-failed", "接続確認の失敗と、再試行できる同じ申請・入力内容")

    inventory, catalog = (browser.new_page(viewport=viewport) for _ in range(2))

    def show_release(details: Page) -> tuple[str, str]:
        open_product_page(details, "変更履歴")
        history = details.get_by_role("table", name="公開版の変更履歴")
        version = history.get_by_role("rowheader", name="第1版", exact=True)
        expect(version, "[publication-retry-one-edition]").to_have_count(1)
        expect(history.get_by_role("row")).to_have_count(2)
        cells = version.locator("..").get_by_role("cell")
        return cells.nth(1).inner_text(), cells.nth(2).inner_text()

    try:
        for panel, role in ((inventory, "提供チーム"), (catalog, "利用チーム")):
            open_portal(api, panel, role)
            panel.get_by_label("表示モード").select_option(mode)
            expect(panel.locator("html")).to_have_attribute("data-mode", mode)
        navigate(inventory, "提供するAPI")
        owner_link = inventory.get_by_role("table", name="API一覧").get_by_role(
            "link", name="在庫", exact=True
        )
        expect(owner_link).to_have_attribute("href", href)
        row = owner_link.locator("xpath=ancestor::tr")
        expect(row).to_contain_text("公開承認待ち")
        capture(inventory, "publication-retry-inventory-pending", "提供一覧には同じ申請が承認待ちで表示")
        owner_link.click()
        expect(inventory.get_by_text("supply · 未掲載", exact=True)).to_be_visible()
        expect(inventory.get_by_role("link", name="変更履歴", exact=True)).to_have_count(0)
        capture(inventory, "publication-retry-detail-unlisted", "失敗中の商品詳細は未掲載で公開版がない")
        navigate(catalog, "APIカタログ")
        expect(catalog.get_by_text("該当するAPIはありません。", exact=True)).to_be_visible()
        expect(catalog.get_by_role("link", name="在庫", exact=True)).to_have_count(0)
        capture(catalog, "publication-retry-catalog-unlisted", "失敗中は利用者のカタログに掲載されない")

        with page.expect_response(lambda response: response.url.endswith(endpoint)) as retried:
            page.once("dialog", lambda dialog: dialog.accept())
            approve.press("Enter")
        winner = retried.value
        assert winner.ok and winner.request.post_data_json == failed.value.request.post_data_json
        assert winner.request.post_data_json["revision"] == submitted["revision"]
        assert winner.json()["published"] and winner.json()["id"] == submitted["id"]
        published = api.get(path, headers=reader).raise_for_status().json()
        assert [row["number"] for row in published["releases"]] == [1]
        expect(card).to_have_count(0)
        done = page.get_by_role("region", name="完了", exact=True)
        finished = done.get_by_role("button", name=re.compile("公開承認依頼.*在庫"))
        expect(finished).to_have_count(1)
        expect(page.get_by_role("status").filter(has_text="公開時の接続確認：成功")).to_have_count(0)
        expect(finished).to_have_attribute("id", "ticket-review-" + ticket)
        video_detail("publication-recovered", finished)
        audited = api.get("/api/audit", headers=auditor, params={"asset_id": item["id"]})
        assert sorted(
            (entry["action"], entry["actor"])
            for entry in audited.raise_for_status().json()
            if entry["action"] in actions
        ) == [("publication.approve", "admin"), ("publication.submit", "provider"), ("publish", "admin")]
        capture(page, "publication-check-retried", "再試行した公開申請が完了列に一件だけ表示")

        navigate(inventory, "提供するAPI")
        inventory.reload()
        expect(row.get_by_role("cell", name="公開中", exact=True)).to_be_visible()
        expect(owner_link).to_have_attribute("href", href)
        capture(
            inventory,
            "publication-retry-inventory-published",
            "再読込した提供一覧は同じ商品を公開中と表示",
        )
        owner_link.click()
        inventory.reload()
        expect(inventory.get_by_text("supply · 公開中", exact=True)).to_be_visible()
        owner_release = show_release(inventory)
        capture(inventory, "publication-retry-detail-release", "再読込した提供者の商品詳細の第1版")
        catalog.reload()
        public_link = catalog.get_by_role("table", name="API一覧").get_by_role(
            "link", name="在庫", exact=True
        )
        expect(public_link).to_have_attribute("href", href)
        public_link.click()
        catalog.reload()
        catalog_release = show_release(catalog)
        release = published["releases"][0]
        assert owner_release == catalog_release == (release["api_version"], release["openapi"])
        capture(
            catalog, "publication-check-one-release", "利用者が同じ商品の公開版の変更履歴で確認した第1版"
        )
    finally:
        inventory.close()
        catalog.close()
