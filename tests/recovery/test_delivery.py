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
        context = browser.new_context()
        page = context.new_page()
        asset, _ = pending(api)
        admin = headers(api, "admin")
        card = open_board(page, url)
        card.get_by_role("button").click()
        card = page.get_by_role("region", name="タスク詳細")
        expect(card.get_by_label("判断理由")).to_be_visible()
        page.wait_for_url("**/#/tasks/REV-*/**")
        other_tab = context.new_page()
        other_tab.goto(page.url)
        other_card = other_tab.get_by_role("region", name="タスク詳細")
        expect(other_card.get_by_label("判断理由")).to_be_visible(timeout=30000)
        reason = "切断前の判断"
        card.get_by_label("判断理由").fill(reason)
        replies = []

        def lose_reply(route):
            response = route.fetch()
            replies.append(response.status)
            if len(replies) == 1:
                route.abort()
            else:
                route.fulfill(response=response)

        page.route("**/publication-decisions", lose_reply)
        with page.expect_event(
            "requestfailed", predicate=lambda req: req.url.endswith("/publication-decisions")
        ):
            page.once("dialog", lambda dialog: dialog.accept())
            card.get_by_role("button", name="この段階を承認").click()
        assert replies == [200]
        assert len(history(api, asset, admin)) == trace[1]["history"]
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        expect(card.get_by_label("判断理由")).to_have_value(reason)
        with page.expect_response("**/publication-decisions"):
            page.once("dialog", lambda dialog: dialog.accept())
            card.get_by_role("button", name="この段階を承認").click()
        assert replies == [200, 409]
        other_card.get_by_label("判断理由").fill("別タブの判断")
        with other_tab.expect_response("**/publication-decisions") as conflict:
            other_tab.once("dialog", lambda dialog: dialog.accept())
            other_card.get_by_role("button", name="この段階を承認").click()
        assert conflict.value.status == 409
        for tab, pending_card in ((page, card), (other_tab, other_card)):
            expect(tab.get_by_text("最新のタスクを表示しました。", exact=False)).to_be_visible()
            done = (
                tab.get_by_role("region", name="完了", exact=True)
                .get_by_role("article")
                .filter(has_text="公開承認依頼")
            )
            expect(done).to_have_count(int(trace[-1]["cardDone"]))
            expect(pending_card).to_have_count(0)
            done.get_by_role("button").click()
            expect(pending_card).to_contain_text(reason)
        assert len(history(api, asset, admin)) == trace[-1]["history"]
        browser.close()


def test_inquiry_delivery(tmp_path):
    """二人が別のブラウザーから回答し、応答消失と連続操作の後も同じ受付番号に初回の回答だけが残る。"""
    from tests.recovery.test_inquiries import second_admin, submit_question

    trace = states("inquiryrace.differentTest")
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path}/portal.db"}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        admin, user = headers(api, "admin"), headers(api, "consumer")
        email = second_admin(api, admin)
        key = submit_question(api, user, 1)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        first, peer = browser.new_page(), browser.new_page()
        open_board(first, url)
        peer.goto(url)
        peer.get_by_text("追加したユーザーでログイン").click()
        peer.get_by_label("登録メールアドレス").fill(email)
        peer.get_by_role("button", name="このユーザーでログイン").click()
        peer.get_by_role("button", name="通知を開く", exact=False).click()
        peer.get_by_role("link", name="タスクボードを開く").click()
        cards = [
            page.get_by_role("region", name="要対応", exact=True).locator("#inquiry-" + key)
            for page in (first, peer)
        ]
        for ticket in cards:
            ticket.get_by_role("button").click()
        cards = [
            page.get_by_role("region", name="タスク詳細").get_by_role("article")
            for page in (first, peer)
        ]
        answers = ["先行回答", "別の回答"]
        for card, answer in zip(cards, answers, strict=True):
            card.get_by_label("回答", exact=False).fill(answer)

        held = []
        responses = []

        def hold(route):
            held.append(route)

        def compete(route):
            response = held[0].fetch()
            responses.append(response)
            held[0].abort()
            other = route.fetch()
            responses.append(other)
            route.fulfill(response=other)

        pattern = "**/inquiries/" + key + "/reply"
        first.route(pattern, hold)
        peer.route(pattern, compete)
        with first.expect_request(pattern):
            cards[0].evaluate("""card => {
                const dataTransfer = new DataTransfer();
                const drag = (target, type) => target.dispatchEvent(new DragEvent(type, {bubbles:true, cancelable:true, dataTransfer}));
                const done = document.querySelector('.task-drop');
                drag(card, 'dragstart'); drag(done, 'drop'); drag(done, 'drop');
                card.querySelector('.task-submit').click();
            }""")
        with peer.expect_response(pattern):
            cards[1].get_by_role("button", name="回答を送信").click()
        assert len(held) == 1 and [r.status for r in responses] == [
            trace[3]["status"],
            trace[4]["status"],
        ]
        saved = responses[0].json()
        expect(first.locator("#app")).not_to_have_attribute("aria-busy", "true")
        first.unroute(pattern, hold)
        cards[0].get_by_label("回答", exact=False).fill(answers[0])
        with first.expect_response(pattern) as retry:
            cards[0].get_by_role("button", name="回答を送信").click()
        assert retry.value.status == 200 and retry.value.json() == saved
        for page, card in zip((first, peer), cards, strict=True):
            done = page.get_by_role("region", name="利用者確認待ち", exact=True).locator(
                "#inquiry-" + key
            )
            expect(done).to_have_count(trace[-1]["commits"])
            expect(card).to_have_count(0)
            done.get_by_role("button").click()
            expect(card).to_contain_text(answers[0])
        browser.close()
