"""カタログで比較した商品が申請と審査状況まで正しく引き継がれることを確かめる。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            1440,
            "light",
            id="desktop-light",
            marks=pytest.mark.case_detail("広い画面の明色で検索結果と商品を並べて確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="desktop-dark",
            marks=pytest.mark.case_detail("広い画面の暗色で検索結果と商品を並べて確認する。"),
        ),
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("幅390pxの明色で商品詳細を別画面として確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("幅390pxの暗色で商品詳細を別画面として確認する。"),
        ),
    ],
)
def test_catalog_application_preserves_selection(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """検索結果から選んだ商品・対象・環境を1件だけ保存し、その申請の現在の担当を確認する。"""
    api, page, _ = portal_session
    owner, requester = (headers(api, role) for role in ("provider", "consumer"))
    name, other_name = "倉庫在庫 照会", "倉庫在庫 集計"
    item, asset = publish(
        api,
        owner,
        {
            **FORM,
            "name": name,
            "offers": {
                "sandbox": {"route": "provider"},
                "production": {"route": "custom", "steps": ["admin", "provider"]},
            },
        },
    )
    _, other = publish(api, owner, {**FORM, "name": other_name, "slug": "stock-total"})
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("combobox", name="表示モード").select_option(theme)
    navigate(page, "APIカタログ")
    query = page.get_by_label("キーワードで検索")
    query.fill("倉庫在庫")
    with page.expect_response("**/api/catalog-page?*") as filtered:
        query.press("Enter")
    assert filtered.value.ok
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    catalog = page.get_by_role("table", name="API一覧")
    expect(catalog.get_by_role("link", name=other_name, exact=True)).to_be_visible()
    catalog.get_by_role("link", name=name, exact=True).press("Enter")
    expect(page.get_by_role("heading", name=name, level=1, exact=True)).to_be_visible()
    comparison = page.get_by_role("navigation", name="検索結果", exact=True)
    if width == 1440:
        expect(comparison.get_by_role("link", name=other_name, exact=True)).to_be_visible()
    else:
        expect(comparison).to_be_hidden()
    expect(page.get_by_text("/items", exact=True)).to_be_visible()
    page.get_by_role("link", name="利用申請へ進む", exact=True).press("Enter")
    expect(page.get_by_role("heading", name="利用申請", level=1, exact=True)).to_be_visible()
    page.locator("#project").select_option("finance")
    page.locator("#grant-kind").select_option("personal")
    page.locator("#environment").select_option("production")
    purpose = "倉庫の棚卸し対象を確認"
    page.locator("#reason").fill(purpose)
    summary = page.get_by_role("complementary", name="申請内容の確認")
    expect(summary).to_have_css(
        "background-color", "rgb(255, 255, 255)" if theme == "light" else "rgb(27, 36, 53)"
    )
    for key, label in (
        ("product", name),
        ("project", "finance"),
        ("target", "自分だけ"),
        ("environment", "本番"),
        ("approval", "管理者 → 提供プロジェクトのメンバー"),
    ):
        expect(summary.locator("#application-summary-" + key)).to_have_text(label)
    evidence = f"catalog-application/{width}-{theme}"
    capture_image(request.node, evidence, page, "before-submit", "申請の確定前")
    sent: list[tuple[str, dict[str, object]]] = []
    page.on(
        "request",
        lambda req: (
            sent.append((req.url, req.post_data_json))
            if req.method == "POST" and req.url.endswith("/requests")
            else None
        ),
    )
    with page.expect_response(
        lambda response: response.request.method == "POST" and response.url.endswith("/requests")
    ) as submission:
        page.get_by_role("button", name="申請する", exact=True).evaluate(
            "button => { button.click(); button.click(); }"
        )
    assert submission.value.status == 201
    result = submission.value.json()
    base = str(api.base_url).rstrip("/")
    expect(page, "[catalog-application-lands-on-mine]").to_have_url(f"{base}/#/mine")
    table = page.get_by_role("table", name="自分の申請", exact=True)
    row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=name, exact=True))
    expect(row).to_contain_text("finance · 本番")
    expect(row).to_contain_text("個人申請")
    expect(row).to_contain_text("1/2段階　管理者")
    expected = {"project": "finance", "personal": True, "environment": "production", "reason": purpose}
    assert len(sent) == 1, "[catalog-application-one-post] 連打しても利用申請を1件だけ送る"
    target, payload = sent[0]
    assert target == base + item + "/requests"
    assert {key: payload[key] for key in expected} == expected
    rows = api.get("/api/requests", headers=requester).raise_for_status().json()
    assert [(r["id"], r["asset_id"], r["status"]) for r in rows] == [
        (result["id"], asset["id"], "pending")
    ]
    expect(table.get_by_role("rowheader", name=other["name"], exact=True)).to_have_count(0)
    capture_image(request.node, evidence, page, "after-submit", "同じ商品の承認待ち")

    # 同じ本人・商品・認証情報で、最終承認の有無と利用環境だけを変える。
    call = invocation_headers(api, requester)
    approved_path = f"/api/invoke/{asset['id']}/production/finance/items"
    other_path = f"/api/invoke/{asset['id']}/sandbox/finance/items"
    assert api.get(approved_path, headers=call).status_code == 403
    decision = "/api/requests/" + result["id"]
    revision = result["revision"]
    for actor, expected_status in ((headers(api, "admin"), 403), (owner, 200)):
        review = api.post(
            decision,
            headers=actor,
            json={"action": "approve", "reason": "対象を確認", "revision": revision},
        ).raise_for_status()
        revision = review.json()["revision"]
        assert api.get(approved_path, headers=call).status_code == expected_status
    assert api.get(other_path, headers=call).status_code == 403
