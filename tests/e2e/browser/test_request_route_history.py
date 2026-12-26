"""同じ本人の利用中の申請から、経路記録の有無を区別できることを確かめる。"""

from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_applicant_distinguishes_route_history(portal_session: PortalSession) -> None:
    """本人の申請で自動承認、商品共通の承認ルール、経路記録のない旧申請を区別する。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    labels = {
        "在庫照会": "自動承認（担当者による審査なし）",
        "配送照会": "商品共通の承認ルール",
        "棚卸照会": "この申請には承認経路の記録がありません。",
    }
    for index, title in enumerate(labels):
        offers = {} if title == "配送照会" else {"sandbox": {"route": "auto"}}
        url, _ = publish(api, owner, {**FORM, "name": title, "slug": f"item-{index}", "offers": offers})
        row = (
            api.post(
                url + "/requests",
                headers=user,
                json={"project": "finance", "environment": "sandbox", "reason": "棚卸"},
            )
            .raise_for_status()
            .json()
        )
        if title == "配送照会":
            api.post(
                "/api/requests/" + row["id"],
                headers=owner,
                json={"action": "approve", "revision": row["revision"], "reason": "確認済み"},
            ).raise_for_status()

    def old_record(route: Route) -> None:
        # 現行の申請では必ず経路が残るため、一覧の応答で旧申請の記録だけを空にする。
        response = route.fetch()
        rows = response.json()
        for entry in rows:
            if entry["asset_name"] == "棚卸照会":
                entry["application"] = {}
        route.fulfill(response=response, json=rows)

    open_portal(api, page, "利用チーム")
    page.route("**/api/requests?incoming=false", old_record)
    navigate(page, "自分の申請")
    listing = page.get_by_role("table", name="自分の申請", exact=True)
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 900})
        for mode in ("light", "dark"):
            page.get_by_label("表示モード").select_option(mode)
            expect(page.locator("html")).to_have_attribute("data-mode", mode)
            toggles = listing.locator("summary").filter(has_text="承認経路")
            expect(toggles).to_have_count(3)
            for toggle in toggles.all():
                if toggle.evaluate("el => el.parentElement.open"):
                    toggle.press("Enter")
            expect(listing.locator("details[open]")).to_have_count(0)
            timelines = listing.get_by_role("list", name="申請から利用開始までの経過")
            expect(timelines).to_have_count(1)
            if width == 390:
                assert listing.evaluate("el => el.scrollWidth <= el.clientWidth")
            capture(page, f"route-closed-{width}-{mode}", "本人の利用中の申請3件を展開する前")
            for title, description in labels.items():
                item = listing.get_by_role("row").filter(
                    has=page.get_by_role("rowheader", name=title, exact=True)
                )
                expect(item).to_contain_text("finance · 検証")
                expect(item).to_contain_text("プロジェクト申請　申請者 consumer")
                expect(item.locator("strong")).to_have_text("利用中")
                panel = item.locator("xpath=following-sibling::tr[1]").locator("details")
                toggle = panel.locator("summary")
                expect(toggle).to_have_text("承認経路")
                toggle.press("Enter")
                expect(panel.locator("p"), "[applicant-route-kind]").to_have_text([description])
                expect(panel.locator("table")).to_have_count(0)
                message = panel.locator("p")
                message.evaluate(
                    "el => window.scrollBy(0, el.getBoundingClientRect().top - innerHeight / 2)"
                )
                # 説明欄は横長の表全体にまたがるため、余白を除く文字列の表示範囲を照合する。
                assert message.evaluate("""el => {
                    const range = document.createRange();
                    range.selectNodeContents(el);
                    const box = el.closest('[role="region"]').getBoundingClientRect();
                    const rects = [...range.getClientRects()];
                    return rects.length && rects.every(r => r.width > 0 && r.height > 0 &&
                        r.left >= Math.max(0, box.left) && r.right <= Math.min(innerWidth, box.right) &&
                        r.top >= 0 && r.bottom <= innerHeight);
                }"""), "[applicant-route-visible]"
            expect(timelines).to_have_count(3)
            capture(
                page, f"route-history-{width}-{mode}", "本人の利用中の申請に保存された承認経路の違い"
            )

    tabs = page.get_by_role("navigation", name="タスクの表示")
    expect(tabs.get_by_role("link", name="自分の申請")).to_have_attribute("aria-current", "page")
    decision_history = tabs.get_by_role("link", name="判断履歴")
    decision_history.press("Enter")
    expect(decision_history).to_have_attribute("aria-current", "page")
    history = page.get_by_role("region", name="自分の判断履歴", exact=True)
    expect(history).to_contain_text("このページに判断履歴はありません")
    expect(history).not_to_contain_text("配送照会")
    completed = tabs.get_by_role("link", name="完了", exact=True)
    completed.press("Enter")
    expect(completed).to_have_attribute("aria-current", "page")
    expect(page.locator('.task-lane[data-lane="完了"]'), "[task-completed-tab]").to_be_visible()
    tabs.get_by_role("link", name="対応待ち").press("Enter")
    expect(page.locator("#task-filter-すべて")).to_have_attribute("aria-pressed", "true")
