"""ヘッダーの配色選択と、ログ・メトリクスの追加条件を実画面で確かめる。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_header_controls_align_and_show_complete_options(portal_session: PortalSession) -> None:
    """各幅で配色と通知のアイコンを中央に揃え、選択欄の直下に全ての選択肢を表示する。"""
    api, page, capture = portal_session
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    mode = page.get_by_role("combobox", name="表示モード")
    options = mode.locator("option")
    for width in (1440, 1101, 1024, 790, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 844})
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "false" if width <= 780 else "true"
        )
        assert page.locator(".mast").evaluate("""mast => {
            const rect = selector => mast.querySelector(selector).getBoundingClientRect()
            const center = box => box.top + box.height/2
            const mode = rect('.mode-control select'), bell = rect('.bell-button')
            const sun = rect('.mode-label'), icon = rect('.bell-icon')
            const centers = [mode, bell, sun, icon].map(center)
            return Math.max(...centers) - Math.min(...centers) <= 1 &&
                Math.abs(sun.left + sun.width/2 - mode.left - mode.width/2) <= 1 &&
                sun.width === icon.width && sun.height === icon.height &&
                [mode, bell].every(box => box.height >= 44 && box.width >= 44)
        }"""), f"[header-control-centers] {width}px"
        mode.click()
        expect(options).to_have_text(["端末設定", "ライト", "ダーク"])
        assert mode.evaluate("""select => {
            const trigger = select.getBoundingClientRect()
            const rows = [...select.options].map(o => o.getBoundingClientRect())
            return rows[0].top >= trigger.bottom + 4 && rows[0].top <= trigger.bottom + 16 &&
                Math.abs(rows[0].right - trigger.right) <= 8 &&
                [...select.options].every((option,i) => {
                    const r = rows[i], text = new Range()
                    text.selectNodeContents(option)
                    const label = text.getBoundingClientRect()
                    return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight &&
                        r.height >= 44 && (i === 0 || r.top >= rows[i-1].bottom) &&
                        label.width > 0 && label.left >= r.left && label.right <= r.right &&
                        option.scrollWidth <= option.clientWidth
                })
        }"""), f"[mode-picker-fits] {width}px"
        if width == 1440:
            capture(page, "mode-picker-wide", "通常幅で表示モードと通知を同じ高さに表示")
            page.keyboard.press("End")
            page.keyboard.press("Enter")
            expect(mode).to_have_value("dark")
        else:
            if width == 320:
                capture(page, "mode-picker-narrow", "320pxの暗色で3つの選択肢の末尾まで表示")
            page.keyboard.press("Escape")
            expect(mode).to_have_value("dark")
        expect(mode).to_be_focused()
    # 通知の件数が変わると検索欄の幅も変わる。2桁と長い表示名を同時に見せて測る。
    for width in (320, 390, 1152):
        page.set_viewport_size({"width": width, "height": 844})
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "false" if width <= 780 else "true"
        )
        metrics = page.locator(".mast").evaluate("""mast => {
            mast.querySelector('#unread-count').textContent = '32'
            mast.querySelector('#actionable-count').textContent = '要対応12'
            mast.querySelector('.account strong').textContent = '長いチーム名を設定している利用者'
            const q = selector => mast.querySelector(selector)
            const rect = selector => q(selector).getBoundingClientRect()
            const centers = ['.mode-label', '.bell-icon', '.personal-menu summary', '#global-query']
                .map(selector => rect(selector).top + rect(selector).height/2)
            const compact = rect('.compact-prompt')
            const style = getComputedStyle(q('#global-query'))
            const context = document.createElement('canvas').getContext('2d')
            context.font = style.font
            const text = context.measureText(q('#global-query').placeholder).width
            const input = rect('#global-query')
            const inputWidth = input.width - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
                - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth)
            const searchFits = compact.width ? compact.right <= input.right : text <= inputWidth
            return {centers, searchFits, text, inputWidth, pageWidth:document.documentElement.scrollWidth}
        }""")
        assert metrics["searchFits"] and metrics["pageWidth"] <= width, (
            f"[header-counts-fit] {width}px {metrics}"
        )
        centers = metrics["centers"]
        assert max(centers) - min(centers) <= 1, f"[header-counts-aligned] {width}px {metrics}"
    page.reload()
    expect(mode).to_have_value("dark", timeout=30000)
    expect(page.locator("html")).to_have_attribute("data-mode", "dark")


@pytest.mark.parametrize(
    ("screen", "endpoint", "width", "theme"),
    (
        pytest.param(
            "アクセスログ",
            "/api/access-logs",
            1440,
            "light",
            id="logs-wide",
            marks=pytest.mark.case_detail(
                "通常幅の明色でリクエストIDと期間を残して追加条件を操作する。"
            ),
        ),
        pytest.param(
            "メトリクス",
            "/api/metrics",
            320,
            "dark",
            id="metrics-small",
            marks=pytest.mark.case_detail("小画面の暗色で期間や表示指標を残して追加条件を操作する。"),
        ),
    ),
)
def test_activity_filters_commit_only_on_apply(
    portal_session: PortalSession, screen: str, endpoint: str, width: int, theme: str
) -> None:
    """主な条件を常時表示し、追加条件の取消と解除を区別して適用時だけ再検索する。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 640 if width == 320 else 900})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(theme)
    navigate(page, screen)
    period = page.get_by_label("期間", exact=True)
    expect(period).to_be_visible()
    period.select_option("1")
    if screen == "アクセスログ":
        page.get_by_label("照合するリクエストID").fill("sample-trace")
    else:
        page.get_by_label("集計間隔").select_option("5")
        page.get_by_label("表示指標").select_option("errors")
    more = page.get_by_role("button", name="詳細条件", exact=True)
    dialog = page.get_by_role("dialog", name="詳細条件", exact=True)
    env = dialog.get_by_label("対象環境", exact=True)
    status = dialog.get_by_label("HTTPステータス", exact=True)
    apply = dialog.get_by_role("button", name="条件を適用", exact=True)
    clear = dialog.get_by_role("button", name="詳細条件をクリア", exact=True)
    cancel = dialog.get_by_role("button", name="キャンセル", exact=True)
    active = page.locator(".active-filters")
    expect(dialog).to_be_hidden()
    reads: list[str] = []
    page.on("request", lambda req: reads.append(req.url) if urlsplit(req.url).path == endpoint else None)
    more.press("Enter")
    expect(dialog).to_be_visible()
    expect(env).to_have_value("")
    expect(dialog.get_by_label("対象API")).to_have_count(0)
    expect(dialog.get_by_label("利用プロジェクト")).to_have_count(0)
    env.select_option("production")
    page.keyboard.press("Escape")
    expect(more).to_be_focused()
    more.click()
    expect(env, "[extra-cancel-restores]").to_have_value("")
    env.select_option("sandbox")
    status.select_option("403")
    assert not reads, "[extra-edit-no-read]"
    capture(page, "extra-filter-dialog", "対象環境とHTTPステータスを選択し、確定操作を表示")
    if width == 320:
        # ソフトキーボード等で高さが減ったときも、条件だけをスクロールする。
        page.set_viewport_size({"width": width, "height": 420})
        status.scroll_into_view_if_needed()
    for button in (clear, cancel, apply):
        expect(button, "[extra-actions-visible]").to_be_in_viewport(ratio=1)
    assert dialog.evaluate(
        "el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight + 1"
    ), "[extra-actions-visible]"
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    if width == 320:
        page.set_viewport_size({"width": width, "height": 640})
    apply.press("Enter")
    expect(active).to_contain_text("検証、HTTP 403")
    expect(dialog).to_be_hidden()
    expect(period).to_have_value("1")
    assert len(reads) == 1
    query = parse_qs(urlsplit(reads[0]).query)
    assert query["environment"] == ["sandbox"] and query["status"] == ["403"]
    if screen == "アクセスログ":
        assert query["request_id"] == ["sample-trace"]
    else:
        expect(page.get_by_label("表示指標")).to_have_value("errors")
        expect(page.get_by_label("集計間隔")).to_have_value("5")
    capture(page, "extra-filter-applied", "詳細条件を開き直さずに有効な条件を確認")
    more.click()
    clear.click()
    expect(status).to_have_value("")
    expect(env).to_have_value("")
    cancel.click()
    expect(more).to_be_focused()
    expect(active).to_contain_text("検証、HTTP 403")
    more.click()
    expect(status).to_have_value("403")
    expect(env).to_have_value("sandbox")
    assert len(reads) == 1
    clear.press("Enter")
    apply.press("Enter")
    expect(active).to_have_count(0)
    expect(period).to_have_value("1")
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert len(reads) == 2
    assert not {"environment", "status"} & parse_qs(urlsplit(reads[-1]).query).keys()
