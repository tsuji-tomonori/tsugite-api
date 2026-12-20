"""環境別の同意・回答と、承認方法の優先順位を利用者の操作で確認する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("狭幅・明色で申請する。")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅・暗色で申請する。")
        ),
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅・明色で申請する。")
        ),
        pytest.param(
            1440, "dark", id="desktop-dark", marks=pytest.mark.case_detail("通常幅・暗色で申請する。")
        ),
    ],
)
def test_environment_approval_modes(portal_session: PortalSession, width: int, mode: str) -> None:
    """同意した環境の回答だけを送り、商品共通の属性承認と明示的な手動審査を区別する。"""
    api, page, capture = portal_session
    admin, owner, user = (headers(api, p) for p in ("admin", "provider", "consumer"))
    api.put(
        "/api/workspace/units/stock-review", headers=admin, json={"kind": "department", "name": "棚卸部"}
    ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "consumer", "unit_id": "stock-review", "title": "棚卸担当"},
    ).raise_for_status()
    cases = {
        "sandbox": ("検証", "auto", "検証用ID", "QA-201", "approved", None),
        "production": ("本番", "provider", "運用用ID", "OP-301", "pending", "provider"),
        "staging": ("準本番", "legacy", "", "", "approved", None),
    }
    form = {
        **FORM,
        "targets": {**FORM["targets"], "staging": "sample-staging"},
        "offers": {
            env: {
                "route": route,
                "instructions": f"{label}の申請には{field}が必要です",
                "terms": f"{label}の棚卸目的だけに使用します",
                "fields": [{"label": field, "required": True, "allowed_values": [answer]}],
            }
            for env, (label, route, field, answer, _, _) in cases.items()
            if field
        },
    }
    path, asset = publish(api, owner, form)
    api.put(
        path + "/policy",
        headers=owner,
        params={"revision": asset["revision"]},
        json={"auto_departments": ["stock-review"], "auto_titles": ["棚卸担当"]},
    ).raise_for_status()
    base = str(api.base_url).rstrip("/")
    endpoint = base + path + "/requests"
    detail = f"{base}/#/api/{asset['id']}"
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    requests: list[dict[str, object]] = []
    page.on(
        "request",
        lambda req: (
            requests.append(req.post_data_json) if req.method == "POST" and req.url == endpoint else None
        ),
    )
    receipts: list[str] = []
    for env, (label, route, field, answer, state, stage) in cases.items():
        page.goto(detail)
        link = "別の環境・申請対象を選ぶ" if receipts else "利用申請へ進む"
        page.get_by_role("link", name=link, exact=True).click()
        page.locator("#environment").select_option(env)
        page.locator("#reason").fill(f"{label}の在庫を確認する")
        button = page.get_by_role("button", name="申請する", exact=True)
        pending = len(requests)
        if field:
            expect(page.get_by_text(f"{label}の申請には{field}が必要です", exact=True)).to_be_visible()
            expect(page.get_by_text(f"{label}の棚卸目的だけに使用します", exact=True)).to_be_visible()
            answer_box = page.get_by_label(f"{field}（必須）", exact=True)
            consent = page.locator(f"#agree-{env}")
            expect(consent).not_to_be_checked()
            button.click()
            expect(answer_box).to_be_focused()
            expect(page.get_by_role("alert")).to_have_text(f"{field}を入力してください")
            assert len(requests) == pending
            answer_box.fill(answer)
            button.click()
            expect(consent).to_be_focused()
            expect(page.get_by_role("alert")).to_have_text("利用規約への同意が必要です")
            assert len(requests) == pending
            capture(
                page, f"environment-{env}-before", f"{label}では必須回答を入力しても同意するまで未送信"
            )
            consent.check()
        with page.expect_response(
            lambda response: response.request.method == "POST" and response.url == endpoint
        ) as saved:
            button.click()
        assert saved.value.status == 201
        response = saved.value.json()
        receipts.append(response["id"])
        assert len(requests) == pending + 1
        assert response["environment"] == requests[-1]["environment"] == env
        assert (response["status"], response["stage"]) == (state, stage)
        application = response["application"]
        assert application["route"] == route
        assert application["terms_accepted"] is bool(field)
        assert application["answers"] == requests[-1]["answers"] == ({field: answer} if field else {})
        expect(page).to_have_url(f"{base}/#/mine")
        row = page.get_by_role("row").filter(has_text=f"{label}の在庫を確認する")
        expect(
            row.get_by_text("利用中" if state == "approved" else "承認待ち", exact=True)
        ).to_be_visible()
        capture(page, f"environment-{env}-after", f"{label}では選択した承認方法で結果を表示")
    listed = api.get("/api/requests", params={"asset_id": asset["id"]}, headers=user).raise_for_status()
    assert {row["id"] for row in listed.json()} == set(receipts)
