"""同じ下書きを一回だけ申請し、並列審査の進捗と初回公開版を提供者が確認する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate, open_product_page
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]

VIEWS = (
    pytest.param(390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色")),
    pytest.param(390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色")),
    pytest.param(1280, "light", id="standard-light", marks=pytest.mark.case_detail("1280pxの明色")),
    pytest.param(1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("1280pxの暗色")),
    pytest.param(1440, "light", id="wide-light", marks=pytest.mark.case_detail("1440pxの明色")),
    pytest.param(1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色")),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_chapter12_submits_selected_draft(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """一覧から選んだ同じ仕様版を、提出時の並列審査から掲載まで追う。"""
    api, page, _ = portal_session
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    stages = (
        ("ch12-quality", "品質管理"),
        ("ch12-security", "セキュリティ"),
        ("ch12-release", "公開責任者"),
    )
    for identifier, name in stages:
        api.put(
            "/api/workspace/units/" + identifier,
            headers=admin,
            json={"name": name, "kind": "project"},
        ).raise_for_status()
        api.post(
            "/api/members",
            headers=admin,
            json={
                "full_name": name,
                "email": identifier + "@example.test",
                "role": "consumer",
                "project": identifier,
            },
        ).raise_for_status()
    # 合成試験だけでプロジェクト名を公開し、提供者に許可された名前で経路を確認する。
    api.put(
        "/api/workspace/metadata/project",
        headers=admin,
        json={"label": "プロジェクト", "public_values": True},
    ).raise_for_status()
    visible = api.get("/api/workspace", headers=owner).raise_for_status().json()["units"]
    assert {key for key, _ in stages} <= {unit["id"] for unit in visible}
    policy = api.get("/api/publication-policy", headers=admin).raise_for_status().json()
    nodes = [
        {"reviewer": "member/" + key, "after": [0, 1] if position == 2 else []}
        for position, (key, _) in enumerate(stages)
    ]
    api.put(
        "/api/publication-policy", headers=admin, json={"revision": policy["revision"], "flow": nodes}
    ).raise_for_status()
    response = {"responses": {"200": {"description": "成功"}}}
    spec = {
        "openapi": "3.1.0",
        "info": {"title": "合成入出庫予定", "version": "1.0.0"},
        "paths": {"/inbound": {"get": response}, "/outbound": {"get": response}},
    }
    title = "合成入出庫予定"
    draft, peer = [
        api.post(
            "/api/apis",
            headers=owner,
            json={
                **FORM,
                "name": name,
                "slug": slug,
                "targets": {"sandbox": "sample-sandbox"},
                "spec": spec,
            },
        )
        .raise_for_status()
        .json()
        for name, slug in ((title, "ch12-publication-draft"), ("合成比較用の下書き", "ch12-peer"))
    ]
    detail_path = "/api/apis/" + draft["id"]
    peer_path = "/api/apis/" + peer["id"]
    assert not api.get(detail_path, headers=user).is_success
    page.set_viewport_size({"width": width, "height": 940})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "提供するAPI")
    link = page.get_by_role("table", name="API一覧").get_by_role("link", name=title, exact=True)
    writes: list[tuple[str, str]] = []

    def record(wire: Request) -> None:
        path = urlsplit(wire.url).path
        if path.startswith("/api/") and wire.method in {"POST", "PUT", "PATCH", "DELETE"}:
            writes.append((wire.method, path))

    page.on("request", record)
    link.press("Enter")
    expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="提供するAPIへ戻る", exact=True)).to_be_visible()
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    else:
        inventory = page.get_by_role("navigation", name="提供するAPIの一覧", exact=True)
        expect(inventory.get_by_role("link", name=title, exact=True)).to_have_attribute(
            "aria-current", "page"
        )
        expect(inventory.get_by_role("link", name="合成比較用の下書き", exact=True)).to_be_visible()
    preview = page.get_by_role("region", name="保存した下書きの公開内容")
    expect(preview).to_contain_text("対象環境　検証")
    expect(preview).to_contain_text("版 1.0.0")
    expect(preview).to_contain_text("OpenAPI 3.1.0 / 2操作")
    expect(preview).to_contain_text("申請 → 品質管理のメンバー")
    expect(preview).to_contain_text("申請 → セキュリティのメンバー")
    expect(preview).to_contain_text("1・2 → 公開責任者のメンバー")
    expect(preview).to_contain_text("その時点の承認経路が記録されます")
    submit = page.get_by_role("button", name="公開申請する", exact=True)
    expect(submit).to_be_visible()
    assert not writes
    capture_scene(request.node, page, 446, 0, "provider", preview)
    capture_image(
        request.node,
        f"chapter12/{width}-{theme}",
        page,
        "saved-draft-publication-preview",
        "保存した下書きの対象環境・仕様版・承認経路を確定前に確認",
    )
    endpoint = detail_path + "/publication"
    with page.expect_response(
        lambda r: r.request.method == "PUT" and urlsplit(r.url).path == endpoint
    ) as response:
        submit.press("Enter")
    assert response.value.ok
    expect(page.get_by_role("heading", name="公開申請の進捗")).to_be_visible()
    assert writes == [("PUT", endpoint)]
    current = api.get(detail_path, headers=owner).raise_for_status().json()
    assert current["id"] == draft["id"] and not current["published"]
    assert [node["reviewer"] for node in current["publication_nodes"]] == [
        node["reviewer"] for node in nodes
    ]
    peer_before = api.get(peer_path, headers=owner).raise_for_status().json()
    assert peer_before["revision"] == peer["revision"]

    quality, security, responsibility = (headers(api, key + "@example.test") for key, _ in stages)
    reviewers = (quality, security, responsibility)
    reasons = ("検証用の入出庫の応答を確認", "検証環境の公開範囲を確認", "提出した仕様の掲載を確認")
    expected_states = (
        ["ready", "ready", "waiting"],
        ["approved", "ready", "waiting"],
        ["approved", "approved", "ready"],
    )
    review_endpoint = detail_path + "/publication-decisions"
    for index, (reviewer, reason) in enumerate(zip(reviewers[:2], reasons[:2], strict=True)):
        assert [node["state"] for node in current["publication_nodes"]] == expected_states[index]
        assert api.get(detail_path, headers=responsibility).status_code == 404
        assert api.get(detail_path, headers=user).status_code == 404
        decision = (
            api.post(
                review_endpoint,
                headers=reviewer,
                json={
                    "node": index,
                    "approved": True,
                    "revision": current["revision"],
                    "reason": reason,
                },
            )
            .raise_for_status()
            .json()
        )
        assert (decision["id"], decision["published"]) == (draft["id"], False)
        current = api.get(detail_path, headers=owner).raise_for_status().json()
        assert current["id"] == draft["id"] and not current["releases"]
    assert [node["state"] for node in current["publication_nodes"]] == expected_states[2]
    assert [node["reviewer"] for node in current["publication_nodes"]] == [
        node["reviewer"] for node in nodes
    ]
    last = api.get(detail_path, headers=responsibility).raise_for_status().json()
    assert (last["id"], last["reviewable"], last["revision"]) == (draft["id"], [2], current["revision"])

    navigate(page, "提供するAPI")
    row = link.locator("xpath=ancestor::tr")
    expect(link).to_have_attribute("href", "#/api/" + draft["id"])
    expect(row).to_contain_text("公開承認待ち（3/3段階）　公開責任者のメンバー")
    link.press("Enter")
    expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
    waiting = page.get_by_text("公開責任者のメンバー（誰か1人）（承認待ち）", exact=True)
    graph = page.get_by_role("list").filter(has=waiting)
    expect(graph.get_by_role("listitem"), "[chapter12-final-only-after-parallel]").to_have_text(
        [
            "品質管理のメンバー（誰か1人）（承認済み）",
            "セキュリティのメンバー（誰か1人）（承認済み）",
            "公開責任者のメンバー（誰か1人）（承認待ち）",
        ]
    )
    expect(page.get_by_text("合成入出庫予定 · 1.0.0 · OpenAPI 3.1.0", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="公開申請を承認")).to_have_count(0)
    capture_scene(request.node, page, 446, 4, "provider", graph)
    capture_image(
        request.node,
        f"chapter12/{width}-{theme}",
        page,
        "publication-parallel-final-waiting",
        "並列の2段階が承認済みで、同じ申請の公開責任者だけが承認待ち",
    )

    published = (
        api.post(
            review_endpoint,
            headers=responsibility,
            json={"node": 2, "approved": True, "revision": last["revision"], "reason": reasons[2]},
        )
        .raise_for_status()
        .json()
    )
    assert (published["id"], published["published"], published["environments"]) == (
        draft["id"],
        True,
        ["sandbox"],
    )
    owner_detail = api.get(detail_path, headers=owner).raise_for_status().json()
    reader_detail = api.get(detail_path, headers=user).raise_for_status().json()
    assert owner_detail["id"] == reader_detail["id"] == draft["id"]
    (release,) = owner_detail["releases"]
    assert reader_detail["releases"] == [release]
    assert (release["number"], release["api_version"], release["openapi"]) == (1, "1.0.0", "3.1.0")
    assert release["added"] == ["GET /inbound", "GET /outbound"]

    navigate(page, "提供するAPI")
    page.reload()
    page.get_by_role("heading", level=1).wait_for()
    expect(link).to_have_attribute("href", "#/api/" + draft["id"])
    expect(row.get_by_role("cell", name="公開中", exact=True)).to_be_visible()
    peer_link = page.get_by_role("table", name="API一覧").get_by_role(
        "link", name="合成比較用の下書き", exact=True
    )
    expect(peer_link).to_have_attribute("href", "#/api/" + peer["id"])
    expect(peer_link.locator("xpath=ancestor::tr")).to_contain_text("未掲載")
    link.press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/api/" + draft["id"])
    expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(page.get_by_text("supply · 公開中", exact=True)).to_be_visible()
    expect(page.get_by_text("公開申請の進捗", exact=True)).to_have_count(0)
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        expect(page.get_by_role("link", name="提供するAPIへ戻る", exact=True)).to_be_visible()
    else:
        inventory = page.get_by_role("navigation", name="提供するAPIの一覧", exact=True)
        expect(inventory.get_by_role("link", name=title, exact=True)).to_have_attribute(
            "aria-current", "page"
        )
        expect(inventory.get_by_role("link", name="合成比較用の下書き", exact=True)).to_be_visible()
    open_product_page(page, "変更履歴")
    history = page.get_by_role("table", name="公開版の変更履歴")
    expect(history.get_by_role("row")).to_have_count(2)
    edition = history.get_by_role("rowheader", name="第1版", exact=True).locator("..")
    expect(edition.get_by_role("cell", name=release["api_version"], exact=True)).to_be_visible()
    expect(edition.get_by_role("cell", name=release["openapi"], exact=True)).to_be_visible()
    history_panel = page.locator(".release-history").filter(has=history)
    expect(history_panel).to_be_visible()
    capture_scene(request.node, page, 446, 20, "provider", history_panel)
    capture_image(
        request.node,
        f"chapter12/{width}-{theme}",
        page,
        "publication-provider-release",
        "提供一覧で公開中になった同じ商品を選び、公開版1.0.0と定義3.1.0を参照",
    )
    assert writes == [("PUT", endpoint)]
    assert api.get(peer_path, headers=owner).raise_for_status().json() == peer_before
