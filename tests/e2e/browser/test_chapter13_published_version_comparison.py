"""提供者が同じ商品の旧版と新版の公開履歴を比較し、既存の終了予約へ進む。"""

import sqlite3
from contextlib import closing
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import FORM, headers, invocation_headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で新旧の公開版を比較"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で新旧の公開版を比較"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("標準幅の明色で新旧の公開版を比較"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("標準幅の暗色で新旧の公開版を比較"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で新旧の公開版を比較"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("広幅の暗色で新旧の公開版を比較")
        ),
    ),
)
def test_chapter13_compares_published_successor_before_retirement(
    portal_session: PortalSession, request: pytest.FixtureRequest, tmp_path: Path, width: int, theme: str
) -> None:
    """同じ環境の実際の2公開版だけを比較し、既存の利用権は移さず旧版の終了予約を開く。"""
    api, page, capture = portal_session
    owner, admin, user = (headers(api, role) for role in ("provider", "admin", "consumer"))
    actor = api.get("/api/me", headers=owner).raise_for_status().json()
    assert FORM["owner"] in actor["owners"] and not actor["admin"] and not actor["leads"]

    old_form = deepcopy(FORM)
    old_form.update(
        name="合成棚卸の旧版",
        slug="ch13-stock-old",
        release_note="棚卸照会の初版",
        targets={"sandbox": "sample-sandbox"},
    )
    spec = old_form["spec"]
    spec["openapi"] = "3.1.0"
    spec["info"]["version"] = "1.0.0"
    schema = {"type": "object", "properties": {"warehouse": {"type": "string"}}}
    spec["components"] = {"schemas": {"Stock": schema}}
    operations = spec["paths"]["/items"]["get"]
    operations["responses"]["200"]["content"] = {
        "application/json": {"schema": {"$ref": "#/components/schemas/Stock"}}
    }

    def publish(form: dict) -> str:
        response = api.post("/api/apis", headers=owner, json=form)
        assert response.status_code == 201, response.text
        item = response.json()
        path = f"/api/apis/{item['id']}"
        assert publish_asset(api, path, owner, admin).raise_for_status().json()["published"]
        return item["id"]

    old_id = publish(old_form)
    new_form = deepcopy(old_form)
    new_form.update(
        name="合成棚卸の新版",
        slug="ch13-stock-new",
        version_of=old_id,
        release_note="倉庫の識別子を必須化",
    )
    new_form["spec"]["info"]["version"] = "2.0.0"
    new_form["spec"]["components"]["schemas"]["Stock"]["required"] = ["warehouse"]
    new_form["spec"]["paths"]["/items"]["get"]["parameters"] = [
        {
            "name": "warehouse",
            "in": "query",
            "required": True,
            "schema": {"type": "string"},
            "example": "a",
        }
    ]
    new_id = publish(new_form)
    peer_id = publish({**old_form, "name": "比較対象外の公開商品", "slug": "ch13-other-product"})
    published_days = {old_id: "2026-11-27", new_id: "2026-12-04"}
    # 正規の審査で作成済みの合成公開記録だけを固定日付にする。業務状態・仕様・利用権は変えない。
    with closing(sqlite3.connect(tmp_path / "portal.db")) as database, database:
        for asset_id, day in published_days.items():
            updated = database.execute(
                "UPDATE spec_releases SET at = ? WHERE asset_id = ? AND number = 1",
                (day + " 10:00:00.000000", asset_id),
            )
            assert updated.rowcount == 1

    old_api, new_api = f"/api/apis/{old_id}", f"/api/apis/{new_id}"
    grant = (
        api.post(
            old_api + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "従来の棚卸作業"},
        )
        .raise_for_status()
        .json()
    )
    assert (
        api.post(
            "/api/requests/" + grant["id"],
            headers=owner,
            json={"action": "approve", "revision": grant["revision"], "reason": "旧版の用途を確認"},
        )
        .raise_for_status()
        .json()["status"]
        == "approved"
    )
    call = invocation_headers(api, user)
    old_call = f"/api/invoke/{old_id}/sandbox/finance/items"
    new_call = f"/api/invoke/{new_id}/sandbox/finance/items"
    assert api.get(old_call, headers=call).status_code == 200
    assert api.get(new_call, headers=call).status_code == 403

    def edition_snapshot(target: str) -> tuple[dict[str, Any], dict[str, datetime]]:
        requested_at = datetime.now(UTC)
        detail = api.get(target, headers=owner).raise_for_status().json()
        received_at = datetime.now(UTC)
        timestamps: dict[str, datetime] = {}
        for environment, status in detail["provider_version_status"].items():
            as_of = datetime.fromisoformat(status.pop("as_of"))
            assert as_of.utcoffset() == timedelta(0), (target, environment, as_of)
            assert requested_at <= as_of <= received_at, (target, environment, as_of)
            timestamps[environment] = as_of
        assert "sandbox" in timestamps, target
        assert len(set(timestamps.values())) == 1, (target, timestamps)
        return detail, timestamps

    before, read_before = zip(*(edition_snapshot(target) for target in (old_api, new_api)), strict=True)
    assert before[0]["version_root"] == before[1]["version_root"] == old_id

    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "提供するAPI")
    page.get_by_role("link", name=old_form["name"], exact=True).press("Enter")
    page.get_by_text("同じ商品の公開版を比較", exact=True).click()
    target = page.get_by_label("比較する新版", exact=True)
    submit = page.get_by_role("button", name="公開版を比較する", exact=True)
    writes: list[str] = []

    def observe(outgoing: Request) -> None:
        path = urlsplit(outgoing.url).path
        if outgoing.method in {"POST", "PUT", "PATCH", "DELETE"} and path.startswith("/api/"):
            writes.append(path)

    page.on("request", observe)
    target.select_option(peer_id)
    submit.press("Enter")
    expect(page.get_by_text("同じ商品の、比較できる公開済みの新版を選んでください。")).to_be_visible()
    comparison = page.get_by_role("region", name="新旧の公開版の比較")
    expect(comparison).to_have_count(0)
    if not target.is_visible():
        page.get_by_text("同じ商品の公開版を比較", exact=True).click()
    target.select_option(new_id)
    submit.press("Enter")
    expect(comparison).to_be_visible()
    table = comparison.get_by_role("table", name="公開版の変更履歴と差分")
    for detail in reversed(before):
        release = detail["releases"][0]
        row = table.get_by_role("row").filter(
            has=page.get_by_role("rowheader", name=release["api_version"], exact=True)
        )
        assert release["published_at"][:10] == published_days[detail["id"]]
        expect(row).to_contain_text(published_days[detail["id"]])
        expect(row).to_contain_text(release["openapi"])
        expect(row).to_contain_text(release["note"])
    expect(comparison).to_contain_text("共通の提供環境　検証")
    expect(comparison).to_contain_text("変更：GET /items")
    expect(comparison).to_contain_text("変更：Stock")
    expect(comparison).to_contain_text("新版を利用するには、改めて利用申請と承認が必要です。")
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture(
        page,
        "published-version-comparison",
        "同一商品の新旧公開版について公開日、仕様、実際の差分と終了予約を表示",
    )
    capture_scene(request.node, page, 447, 9, "provider", comparison)
    comparison.get_by_role("link", name="この旧版の終了を予約", exact=True).press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/version-retirement/" + old_id)
    expect(page.get_by_label("終了する環境", exact=True)).to_be_visible()
    assert not writes
    after, read_after = zip(*(edition_snapshot(target) for target in (old_api, new_api)), strict=True)
    assert after == before
    for earlier, later in zip(read_before, read_after, strict=True):
        assert earlier.keys() == later.keys()
        assert all(earlier[environment] <= later[environment] for environment in earlier)
    assert api.get(old_call, headers=call).status_code == 200
    assert api.get(new_call, headers=call).status_code == 403
