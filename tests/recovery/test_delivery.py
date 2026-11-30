"""確定応答がブラウザーに届かなかった場合のタスク復元を確認する。"""

import os

import httpx
from playwright.sync_api import expect, sync_playwright

from tests.recovery.contracts import states
from tests.support.catalog import FORM, headers
from tests.support.portal_server import serve_portal


def pending(api):
    owner = headers(api, "provider")
    item = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + item["id"]
    row = api.put(url + "/publication?published=true", headers=owner).raise_for_status().json()
    return url, row["revision"]


def history(api, asset_url, admin):
    return (
        api.get(
            "/api/audit",
            headers=admin,
            params={"asset_id": asset_url.split("/")[-1], "action": "publication.approve"},
        )
        .raise_for_status()
        .json()
    )


def open_board(page, url):
    page.goto(url)
    page.get_by_role("button", name="管理者", exact=True).click()
    page.get_by_role("button", name="通知を開く", exact=False).click()
    page.get_by_role("link", name="タスクボードを開く").click()
    return (
        page.get_by_role("region", name="要対応", exact=True)
        .get_by_role("article")
        .filter(has_text="公開承認依頼")
    )


def test_lost_response(tmp_path):
    """承認の確定応答が消えて古い内容を再送しても、再読込後の完了カードと監査は各一件になる。"""
    trace = states("boarddelivery.lostTest")
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path}/portal.db"}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        asset, _ = pending(api)
        admin = headers(api, "admin")
        card = open_board(page, url)
        reason = "切断前の判断"
        card.get_by_label("判断理由").fill(reason)
        replies = []

        def lose_reply(route):
            response = route.fetch()
            replies.append(response.status)
            route.abort()

        page.route("**/publication-decisions", lose_reply)
        with page.expect_event(
            "requestfailed", predicate=lambda req: req.url.endswith("/publication-decisions")
        ):
            card.get_by_role("button", name="この段階を承認").click()
        assert replies == [200]
        assert len(history(api, asset, admin)) == trace[1]["history"]
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        card.get_by_label("判断理由").fill(reason)
        with page.expect_event(
            "requestfailed", predicate=lambda req: req.url.endswith("/publication-decisions")
        ):
            card.get_by_role("button", name="この段階を承認").click()
        assert replies == [200, 409]
        page.reload()
        done = (
            page.get_by_role("region", name="完了", exact=True)
            .get_by_role("article")
            .filter(has_text=reason)
        )
        expect(done).to_have_count(int(trace[-1]["cardDone"]))
        expect(card).to_have_count(0)
        assert len(history(api, asset, admin)) == trace[-1]["history"]
        browser.close()
