"""合成の本番相当環境で、日次上限到達の実200と同じ期間上限の実429を照合する。"""

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, invocation_headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail(
                "狭幅の明色で上限到達の実応答・通知と同じ期間の拒否を確認する。"
            ),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail(
                "狭幅の暗色で上限到達の実応答・通知と同じ期間の拒否を確認する。"
            ),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail(
                "標準幅の明色で上限到達の実応答・通知と同じ期間の拒否を確認する。"
            ),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail(
                "標準幅の暗色で上限到達の実応答・通知と同じ期間の拒否を確認する。"
            ),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail(
                "広幅の明色で上限到達の実応答・通知と同じ期間の拒否を確認する。"
            ),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail(
                "広幅の暗色で上限到達の実応答・通知と同じ期間の拒否を確認する。"
            ),
        ),
    ],
)
def test_provider_sees_real_quota_terminal_observations(
    portal_session: PortalSession, tmp_path: Path, width: int, mode: str, request: pytest.FixtureRequest
) -> None:
    """直前999は合成の開始条件とし、実際の1,000件目と次回の応答だけを観測として記録する。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    title = "本番相当の在庫日次上限"
    asset = api.post("/api/apis", headers=owner, json={**FORM, "name": title}).raise_for_status().json()
    product = "/api/apis/" + asset["id"]
    publish_asset(api, product, owner).raise_for_status()
    grant = (
        api.post(
            product + "/requests",
            headers=user,
            json={"project": "finance", "environment": "production", "reason": "合成の棚卸し"},
        )
        .raise_for_status()
        .json()
    )
    api.post(
        "/api/requests/" + grant["id"],
        headers=owner,
        json={"action": "approve", "revision": grant["revision"], "reason": "合成の棚卸し"},
    ).raise_for_status()
    data = {
        "asset_id": asset["id"],
        "project": "finance",
        "environment": "production",
        "minutes": 1440,
        "threshold": 1000,
        "stop": True,
    }
    rule = api.put("/api/alerts", headers=owner, json=data).raise_for_status().json()["id"]

    def read(actor):
        return api.get("/api/alerts", headers=actor).raise_for_status().json()[0]

    current = read(owner)
    timestamp = int(datetime.fromisoformat(current["window_ends_at_utc"]).timestamp())
    window = timestamp // 86400 - 1
    db_path = tmp_path / "portal.db"
    assert db_path.is_file()
    with closing(sqlite3.connect(db_path)) as db, db:
        changed = db.execute(
            "UPDATE alert_rules SET calls = 999, window = ? WHERE id = ? AND calls = 0",
            (window, rule),
        )
        assert changed.rowcount == 1
    credential = invocation_headers(api, user)
    invocation = f"/api/invoke/{FORM['slug']}/production/finance/items"
    assert read(owner)["calls"] == 999
    assert not read(owner)["observation"]["threshold_notice_recorded"]
    assert api.get(invocation, headers=credential).status_code == 200
    stopped = api.get(invocation, headers=credential)
    assert stopped.status_code == 429 and "Retry-After" not in stopped.headers
    observation = read(owner)
    assert observation["calls"] == 1000
    assert observation["observation"] == {
        "threshold_notice_recorded": True,
        "threshold_response_status": 200,
        "project_period_rejection_observed": True,
    }
    assert observation["window_ends_at_utc"] == current["window_ends_at_utc"]
    assert read(user)["observation"] is None
    page.set_viewport_size({"width": width, "height": 920})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "アラート")
    row = page.get_by_role("row").filter(has_text=title)
    expect(row).to_contain_text("finance")
    expect(row).to_contain_text("本番")
    expect(row.get_by_role("cell", name="1000件", exact=True)).to_have_count(2)
    expect(row).to_contain_text("到達時の呼び出しの実応答：HTTP 200")
    expect(row).to_contain_text("このプロジェクト別期間上限による HTTP 429 を確認しました。")
    expect(row).to_contain_text("この個別上限による解除予定")
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture_scene(request.node, page, 448, 4, "provider", row.locator(".alert-rule-observation"))
    capture(
        page, "project-quota-observed", "本番相当の日次上限の到達・実応答と同期間上限の拒否、解除予定"
    )
