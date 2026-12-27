"""所属先を変えてもプロジェクトの集計と本人の呼び出しを混同しないことを確かめる。"""

import re
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import Locator, Page, Request, Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, publish
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import FORM, approved, headers
from tests.support.catalog_journey import navigate


def prepare_projects(api: httpx.Client, db_path: Path) -> tuple[datetime, datetime]:
    """通常の申請と二つの時間帯の合成呼び出しを用意する。"""
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    for key, name in (("finance", "A 会計"), ("dispatch", "B 出荷"), ("unrelated", "C 兼務先ではない")):
        api.put(
            "/api/workspace/units/" + key,
            headers=admin,
            json={"kind": "project", "name": name},
        ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "dispatch", "subject": "consumer", "leader": False},
    ).raise_for_status()
    first_asset, first, _ = approved(api, owner, user)
    second, second_asset = publish(api, owner, {**FORM, "slug": "shipping-442", "name": "出荷照会"})
    for endpoint, project, decide in (
        (second, "finance", False),
        (first, "dispatch", True),
        (second, "dispatch", True),
    ):
        row = (
            api.post(
                endpoint + "/requests",
                headers=user,
                json={"project": project, "environment": "sandbox", "reason": "合成の利用申請"},
            )
            .raise_for_status()
            .json()
        )
        if decide:
            api.post(
                "/api/requests/" + row["id"],
                headers=owner,
                json={"action": "approve", "revision": row["revision"], "reason": "申請内容を確認"},
            ).raise_for_status()
    hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    finance_hour, dispatch_hour = hour - timedelta(hours=8), hour - timedelta(hours=4)
    with sqlite3.connect(db_path) as db:
        for key, actor, project, asset, at, status in (
            ("finance-self", "consumer", "finance", first_asset, finance_hour, 200),
            ("finance-peer", "another-member", "finance", first_asset, finance_hour, 200),
            ("finance-old", "consumer", "finance", first_asset, hour - timedelta(hours=30), 200),
            ("dispatch-ok", "consumer", "dispatch", second_asset["id"], dispatch_hour, 200),
            ("dispatch-missing", "consumer", "dispatch", second_asset["id"], dispatch_hour, 404),
            ("dispatch-peer", "another-member", "dispatch", second_asset["id"], dispatch_hour, 200),
        ):
            db.execute(
                """INSERT INTO invocation_logs (
                       request_id, at, actor, owner, project, asset_id, environment, method,
                       operation, status, duration_ms
                   ) VALUES (?, ?, ?, 'supply', ?, ?, 'sandbox', 'GET', '/items', ?, 25)""",
                (
                    key,
                    (at + timedelta(minutes=15)).replace(tzinfo=None).isoformat(sep=" "),
                    actor,
                    project,
                    asset,
                    status,
                ),
            )
    return finance_hour, dispatch_hour


def count_card(page: Page, label: str) -> Locator:
    """該当する集計カードの値だけを選ぶ。"""
    return page.locator(".stat").filter(has=page.get_by_text(label, exact=True)).locator("strong")


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で所属を切り替える。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で所属を切り替える。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色で所属を切り替える。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅・暗色で所属を切り替える。"),
        ),
    ),
)
def test_dashboard_project_scope(
    portal_session: PortalSession, tmp_path: Path, width: int, mode: str
) -> None:
    """二つの所属に独立したUTC集計を表示し、集計失敗でも選んだ所属の申請と本人ログを保つ。"""
    api, page, capture = portal_session
    finance_hour, dispatch_hour = prepare_projects(api, tmp_path / "portal.db")
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "利用状況")
    tabs = page.get_by_role("navigation", name="利用状況の表示")
    expect(tabs.get_by_role("button")).to_have_text(["直近24時間", "メトリクス", "最近の呼び出し"])
    position = tabs.bounding_box()
    assert position
    queries: list[tuple[str, dict[str, list[str]]]] = []

    def observe(request: Request) -> None:
        endpoint = urlsplit(request.url)
        if endpoint.path in {"/api/metrics", "/api/requests"}:
            assert request.method == "GET"
            queries.append((endpoint.path, parse_qs(endpoint.query)))

    def record_log(route: Route) -> None:
        assert route.request.method == "GET"
        endpoint = urlsplit(route.request.url)
        queries.append((endpoint.path, parse_qs(endpoint.query)))
        route.continue_()

    page.on("request", observe)
    page.route(re.compile(r"/api/access-logs\?"), record_log)
    page.get_by_role("button", name="所属プロジェクトで絞る", exact=True).press("Enter")
    selector = page.get_by_role("combobox", name="利用プロジェクト", exact=True)
    expect(selector).to_be_visible()
    assert not selector.evaluate("(input) => input.required")
    expect(selector.locator("option")).to_have_text(["A 会計", "B 出荷"])
    expect(selector).to_have_value("finance")
    assert tabs.bounding_box() == position, "[dashboard-filter-tabs]"
    expect(
        page.get_by_text("現在の絞り込み：A 会計", exact=True), "[dashboard-project-label]"
    ).to_be_visible()
    expect(page.get_by_text(re.compile(r"直近24時間・1時間ごと（UTC）"))).to_be_visible()
    expect(count_card(page, "直近24時間の呼び出し")).to_have_text("2")
    expect(count_card(page, "直近24時間のエラー")).to_have_text("0")
    expect(count_card(page, "承認待ち")).to_have_text("1")
    expect(count_card(page, "承認済みの利用申請")).to_have_text("1")
    expect(count_card(page, "利用中の契約")).to_have_count(0)
    expect(
        page.get_by_text("本人の個人申請と、所属先全員向けの共有申請を集計します。", exact=False)
    ).to_be_visible()
    expect(page.get_by_text("件数は現在の利用可否を示しません。", exact=False)).to_be_visible()
    recent = page.locator(".recent-call")
    expect(recent).to_have_count(1)
    expect(recent.get_by_role("link")).to_have_attribute("href", "#/logs/finance-self")
    capture(page, "dashboard-project-finance", "会計のUTC集計と、同じ所属の本人ログだけを表示")

    page.route(
        "**/api/metrics?**",
        lambda route: route.fulfill(status=503, json={"detail": "合成の集計失敗"}),
        times=1,
    )
    selector.select_option("dispatch")
    page.get_by_role("button", name="選んだプロジェクトを表示", exact=True).press("Enter")
    expect(page.get_by_text("現在の絞り込み：B 出荷", exact=True)).to_be_visible()
    expect(page.get_by_text("メトリクスを取得できませんでした。", exact=True)).to_be_visible()
    assert tabs.bounding_box() == position, "[dashboard-error-tabs]"
    expect(count_card(page, "直近24時間の呼び出し")).to_have_count(0)
    expect(count_card(page, "承認待ち"), "[dashboard-project-requests-after-error]").to_have_text("0")
    expect(
        count_card(page, "承認済みの利用申請"), "[dashboard-project-requests-after-error]"
    ).to_have_text("2")
    expect(recent.get_by_role("link")).to_have_count(2)
    for key in ("dispatch-ok", "dispatch-missing"):
        expect(recent.get_by_role("link", name=re.compile(key))).to_have_attribute(
            "href", "#/logs/" + key
        )
    expect(recent.get_by_role("link", name=re.compile("finance-self|dispatch-peer"))).to_have_count(0)
    capture(page, "dashboard-project-metrics-failure", "出荷の集計だけ失敗しても申請と本人ログを保持")

    page.get_by_role("button", name="利用状況を再読み込み", exact=True).press("Enter")
    expect(selector).to_have_value("dispatch")
    expect(count_card(page, "直近24時間の呼び出し")).to_have_text("3")
    expect(count_card(page, "直近24時間のエラー")).to_have_text("1")
    bars = page.locator(".time-bar")
    period = page.locator(".chart-scroll").filter(has=bars.first)
    expect(bars).to_have_count(25)
    assert min(bars.evaluate_all("(nodes) => nodes.map(n => n.getBoundingClientRect().width)")) >= 24
    peak = period.get_by_role("button", name=re.compile("呼び出し件数 3$"))
    expect(peak).to_have_count(1)
    expect(peak).to_have_accessible_name(
        dispatch_hour.strftime("%Y-%m-%d %H:%M UTC") + " · 呼び出し件数 3"
    )
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    capture(page, "dashboard-project-recovered", "出荷だけを読み直したUTC集計と本人ログ")
    assert ("/api/requests", {}) in queries
    metric_params = [params for endpoint, params in queries if endpoint == "/api/metrics"]
    log_params = [
        params
        for endpoint, params in queries
        if endpoint == "/api/access-logs" and params.get("limit") == ["4"]
    ]
    assert [params["project"] for params in metric_params] == [["finance"], ["dispatch"], ["dispatch"]]
    assert len(log_params) == len(metric_params)
    assert all(metric["minutes"] == ["60"] for metric in metric_params)
    assert all(log["scope"] == ["personal"] for log in log_params)

    def period_key(params: dict[str, list[str]]) -> tuple[str, str, str]:
        return params["project"][0], params["start"][0], params["end"][0]

    assert sorted(map(period_key, metric_params)) == sorted(map(period_key, log_params))
    for _, start_text, end_text in map(period_key, metric_params):
        start, end = (datetime.fromisoformat(value) for value in (start_text, end_text))
        assert end - start == timedelta(hours=24)
        assert start.utcoffset() == end.utcoffset() == timedelta(0)
    with page.expect_request(
        lambda req: (
            urlsplit(req.url).path == "/api/access-logs"
            and parse_qs(urlsplit(req.url).query).get("numbered") == ["true"]
        )
    ) as drilldown:
        peak.press("Enter")
    expect(page.get_by_role("table", name="アクセスログ一覧")).to_be_visible()
    window = parse_qs(urlsplit(drilldown.value.url).query)
    assert window["project"] == ["dispatch"] and window["scope"] == ["personal"]
    assert window["start"] == [dispatch_hour.isoformat()] and finance_hour < dispatch_hour
    assert window["end"] == [(dispatch_hour + timedelta(hours=1)).isoformat()]
    capture(page, "dashboard-project-own-window", "同じ出荷の時間帯で本人ログに移動")


def prepare_investigation(api: httpx.Client, db_path: Path) -> tuple[datetime, datetime]:
    """最多呼び出し・最多エラー・最長応答を別の時間帯に置く。"""
    finance, dispatch = prepare_projects(api, db_path)
    admin = headers(api, "admin")
    api.put(
        "/api/workspace/units/quiet",
        headers=admin,
        json={"kind": "project", "name": "D 記録なし"},
    ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "quiet", "subject": "consumer", "leader": False},
    ).raise_for_status()
    with sqlite3.connect(db_path) as db:
        assets = dict(db.execute("SELECT project, asset_id FROM invocation_logs"))
        dispatch_calls = dispatch - timedelta(hours=2)
        dispatch_earlier_errors = dispatch - timedelta(hours=3)
        rows = [
            *((f"high-volume-{i}", "dispatch", dispatch_calls, 200, 20) for i in range(5)),
            ("dispatch-e2", "dispatch", dispatch, 500, 25),
            ("dispatch-earlier-1", "dispatch", dispatch_earlier_errors, 429, 20),
            ("dispatch-earlier-2", "dispatch", dispatch_earlier_errors, 404, 20),
            ("dispatch-slow", "dispatch", dispatch - timedelta(hours=1), 200, 1200),
            ("finance-slow-old", "finance", finance + timedelta(hours=1), 200, 900),
            ("finance-slow-new", "finance", finance + timedelta(hours=5), 200, 900),
        ]
        db.executemany(
            """INSERT INTO invocation_logs (
                   request_id, at, actor, owner, project, asset_id, environment, method,
                   operation, status, duration_ms
               ) VALUES (?, ?, 'consumer', 'supply', ?, ?, 'sandbox', 'GET', '/items', ?, ?)""",
            [
                (
                    key,
                    (at + timedelta(minutes=15)).replace(tzinfo=None).isoformat(sep=" "),
                    project,
                    assets[project],
                    status,
                    elapsed,
                )
                for key, project, at, status, elapsed in rows
            ],
        )
    return finance + timedelta(hours=5), dispatch


@pytest.mark.parametrize(
    ("width", "mode", "metric"),
    (
        pytest.param(
            390,
            "dark",
            "errors",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で同値の最多エラーから直近の枠を選ぶ。"),
        ),
        pytest.param(
            1440,
            "light",
            "latency",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色でエラー0件なら同値の最長応答の直近を選ぶ。"),
        ),
    ),
)
def test_dashboard_project_investigation(
    portal_session: PortalSession, tmp_path: Path, width: int, mode: str, metric: str
) -> None:
    """所属先のUTC集計で示した時間帯だけを、同じ所属の本人ログで調べられる。"""
    api, page, capture = portal_session
    finance, dispatch = prepare_investigation(api, tmp_path / "portal.db")
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "利用状況")
    page.get_by_role("button", name="所属プロジェクトで絞る", exact=True).press("Enter")
    selector = page.get_by_role("combobox", name="利用プロジェクト", exact=True)
    show = page.get_by_role("button", name="選んだプロジェクトを表示", exact=True)
    link = page.get_by_role("button", name="この時間帯の本人ログを開く", exact=True)
    info = page.get_by_role("region", name="プロジェクトの利用集計", exact=True)

    if metric == "errors":
        selector.select_option("quiet")
        show.press("Enter")
        expect(page.get_by_text("現在の絞り込み：D 記録なし", exact=True)).to_be_visible()
        expect(info.get_by_text("直近24時間に呼び出しはありません。", exact=False)).to_be_visible()
        expect(count_card(page, "直近24時間の呼び出し")).to_have_text("0")
        expect(count_card(page, "直近24時間の最大応答時間")).to_have_text("—")
        expect(link).to_have_count(0)
        capture(page, "dashboard-quiet-project", "正常な集計の呼び出しゼロには調査枠を出さない")
        page.route(
            lambda url: urlsplit(url).path == "/api/metrics" and "project=quiet" in url,
            lambda route: route.fulfill(status=503, json={"detail": "合成の集計失敗"}),
            times=1,
        )
        show.press("Enter")
        expect(info.get_by_text("メトリクスを取得できませんでした。", exact=True)).to_be_visible()
        expect(info.get_by_text("直近24時間に呼び出しはありません。", exact=False)).to_have_count(0)
        expect(count_card(page, "直近24時間の呼び出し")).to_have_count(0)
        expect(count_card(page, "承認済みの利用申請")).to_have_text("0")
        expect(link).to_have_count(0)
        capture(page, "dashboard-project-investigation-failed", "取得失敗を正常な呼び出しゼロと区別")
        selector.select_option("dispatch")
        show.press("Enter")
        project, peak = "dispatch", dispatch
        title, detail = "エラーが最も多い時間帯", "エラー 2 件"
        counts, requests = (
            ("12", "4", "1", "1,200 ms"),
            {"dispatch-ok", "dispatch-missing", "dispatch-e2"},
        )
    else:
        project, peak = "finance", finance
        title, detail = "応答に最も時間がかかった時間帯", "最大応答時間 900 ms"
        counts, requests = ("4", "0", "0", "900 ms"), {"finance-slow-new"}
    for label, expected in zip(
        ("呼び出し", "エラー", "拒否（401・403・429）", "最大応答時間"), counts, strict=True
    ):
        expect(count_card(page, "直近24時間の" + label)).to_have_text(expected)
    expect(info.get_by_role("heading", name=title, exact=True)).to_be_visible()
    end = peak + timedelta(hours=1)
    period = " ～ ".join(stamp.strftime("%Y-%m-%d %H:%M:%S UTC") for stamp in (peak, end))
    expect(
        info.get_by_text(f"{period} · {detail}", exact=True), "[dashboard-project-recommended-window]"
    ).to_be_visible()
    capture(page, "dashboard-project-investigation", title)
    with page.expect_request(lambda req: urlsplit(req.url).path == "/api/access-logs") as consulted:
        link.press("Enter")
    query = parse_qs(urlsplit(consulted.value.url).query)
    assert {key: query[key] for key in ("project", "scope", "start", "end")} == {
        "project": [project],
        "scope": ["personal"],
        "start": [peak.isoformat()],
        "end": [end.isoformat()],
    }
    table = page.get_by_role("table", name="アクセスログ一覧")
    expect(table.locator("tbody").get_by_role("row")).to_have_count(len(requests))
    for request_id in requests:
        expect(table.get_by_role("link", name=request_id, exact=True)).to_be_visible()
    capture(page, "dashboard-project-investigation-logs", "選んだ時間帯・所属の本人ログだけを表示")

    selected, status_text = (
        ("dispatch-missing", "クライアントエラー（HTTP 404）")
        if metric == "errors"
        else ("finance-slow-new", "成功（HTTP 200）")
    )
    table.get_by_role("link", name=selected, exact=True).press("Enter")
    detail_table = page.get_by_role("table", name="呼び出しの詳細")
    expect(detail_table).to_contain_text(status_text)
    expect(
        detail_table.get_by_role("row").filter(
            has=page.get_by_role("rowheader", name="リクエストID", exact=True)
        )
    ).to_contain_text(selected)
    capture(page, "dashboard-project-investigation-detail", "調査枠から開いた本人の呼び出し詳細")
    page.get_by_role("button", name="このIDで問い合わせる", exact=True).press("Enter")
    expect(page.locator("p.mono").filter(has_text=selected)).to_be_visible()
    draft = "この時間帯の呼び出しを確認してください"
    page.get_by_label("問い合わせ内容").fill(draft)
    prior_receipts = api.get("/api/inquiries", headers=headers(api, "consumer")).raise_for_status()
    assert prior_receipts.json() == []
    with page.expect_response(
        lambda response: (
            response.request.method == "POST" and urlsplit(response.url).path == "/api/inquiries"
        )
    ) as submitted:
        page.get_by_role("button", name="問い合わせを送信", exact=True).press("Enter")
    assert submitted.value.status == 201
    receipt = submitted.value.json()["inquiry_id"]
    question = f"リクエストID　{selected}\n{draft}"
    assert submitted.value.request.post_data_json["question"] == question
    assert submitted.value.json()["question"] == question
    expect(page.get_by_text("受付番号 " + receipt, exact=True)).to_be_visible()
    capture(page, "dashboard-project-investigation-receipt", "選んだ呼び出しIDの問い合わせ受付")
    page.get_by_role("link", name="自分の問い合わせ", exact=True).click()
    record = page.get_by_role("row").filter(has_text=receipt)
    expect(record).to_contain_text(selected)
    expect(record).to_contain_text(draft)
