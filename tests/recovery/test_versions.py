"""前版の配布画面とバックエンドを実際に起動し、配備・切り戻し時の承認を検証する。"""

import os
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

from tests.recovery.contracts import states
from tests.recovery.test_delivery import history, open_board, pending
from tests.support.catalog import headers
from tests.support.portal_server import ROOT, serve_portal


def previous():
    root = Path(os.environ["RECOVERY_BASE_DIR"]).resolve()
    assert root != ROOT and (root / ".venv/bin/python").is_file()
    return {"root": root, "python": str(root / ".venv/bin/python")}


def test_old_screen(tmp_path, record_property):
    """新旧の画面とAPIを両方向に組み合わせ、承認と監査が一度だけ確定する。"""
    import json

    trace = states("releasepair.oldScreenTest")
    responses = []
    for index, (screen, server) in enumerate(((previous(), {}), ({}, {**previous(), "migrate": False}))):
        env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path}/{index}.db"}
        with (
            serve_portal(env, **screen) as origin,
            httpx.Client(base_url=origin, trust_env=False) as api,
            sync_playwright() as pw,
        ):
            asset, _ = pending(api)
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
            page = browser.new_page()
            card = open_board(page, origin)
            expect(card).to_be_visible(timeout=30000)
            ticket_layout = card.locator(".task-ticket").count() == 1
            if ticket_layout:
                card.get_by_role("button").click()
                card = page.get_by_role("region", name="タスク詳細")
            card.get_by_label("判断理由").fill("画面から承認")
            with (
                serve_portal(env, **server) as target,
                httpx.Client(base_url=target, trust_env=False) as current,
            ):
                # デモ用署名鍵はプロセスごとに異なるため、同じ管理者の新しいセッションを渡す。
                admin = headers(current, "admin")
                page.evaluate(
                    "(token) => window.portalSession.setItem('access', token)",
                    admin["Authorization"].removeprefix("Bearer "),
                )
                forwarded = []

                def forward(route):
                    path = route.request.url.removeprefix(origin)
                    response = route.fetch(url=target + path)
                    if path.endswith("/publication-decisions"):
                        forwarded.append(response.status)
                        # 同じ画面で確定応答を受信する前に、同じ版と本文を再送する。
                        duplicate = route.fetch(url=target + path)
                        forwarded.append(duplicate.status)
                        duplicate.dispose()
                    route.fulfill(response=response)

                page.route("**/api/**", forward)
                approve = card.get_by_role("button", name="この段階を承認")
                if approve.get_attribute("data-approval-confirmation") == "true":
                    with page.expect_event("dialog"):
                        page.once("dialog", lambda dialog: dialog.accept())
                        approve.click()
                else:
                    approve.click()
                done = page.get_by_role("region", name="完了", exact=True)
                if ticket_layout:
                    done.get_by_role("button").click()
                    done = page.get_by_role("region", name="タスク詳細")
                expect(done).to_contain_text("画面から承認")
                assert forwarded == [200, 409], "[old-screen-duplicate]"
                responses.append(forwarded)
                assert len(history(current, asset, admin)) == trace[-1]["history"]
            browser.close()
    record_property("screen_retries", json.dumps(responses))


def test_old_server(tmp_path):
    """新版で作った申請を移行済みDBに残し、前版のAPIで読み直して一度だけ承認できる。"""
    trace = states("releasepair.oldServerTest")
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path}/portal.db"}
    with serve_portal(env) as new, httpx.Client(base_url=new, trust_env=False) as current:
        asset, revision = pending(current)
    with (
        serve_portal(env, **previous(), migrate=False) as old,
        httpx.Client(base_url=old, trust_env=False) as api,
    ):
        admin = headers(api, "admin")
        detail = api.get(asset, headers=admin).raise_for_status().json()
        assert detail["revision"] == revision and not detail["published"]
        decision = {"approved": True, "reason": "切り戻し後の判断", "revision": revision}
        endpoint = asset + "/publication-decisions"
        result = api.post(endpoint, headers=admin, json=decision).raise_for_status().json()
        assert result["published"] == (not trace[-1]["pending"])
        assert api.post(endpoint, headers=admin, json=decision).status_code == 409
        assert len(history(api, asset, admin)) == trace[-1]["history"]
    with serve_portal(env, migrate=False) as new, httpx.Client(base_url=new, trust_env=False) as current:
        admin = headers(current, "admin")
        assert current.get(asset, headers=admin).raise_for_status().json()["published"]
        assert len(history(current, asset, admin)) == trace[-1]["history"]
