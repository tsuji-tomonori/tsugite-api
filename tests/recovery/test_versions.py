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
    assert root != ROOT and (root / "packages/frontend/dist/pyscript.json").is_file()
    return {"root": root, "python": str(root / ".venv/bin/python")}


def test_old_screen(tmp_path):
    """前版で開いた承認カードから移行後のAPIに判断を送り、一件の完了と監査を確認する。"""
    trace = states("releasepair.oldScreenTest")
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path}/portal.db"}
    with (
        serve_portal(env, **previous()) as old,
        httpx.Client(base_url=old, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        asset, _ = pending(api)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        card = open_board(page, old)
        card.get_by_label("判断理由").fill("旧画面で判断")
        with serve_portal(env) as new, httpx.Client(base_url=new, trust_env=False) as current:
            # デモ用署名鍵はプロセスごとに異なるため、同じ管理者の新しいセッションを渡す。
            admin = headers(current, "admin")
            page.evaluate(
                "(token) => window.portalSession.setItem('access', token)",
                admin["Authorization"].removeprefix("Bearer "),
            )
            forwarded = []

            def forward(route):
                path = route.request.url.removeprefix(old)
                response = route.fetch(url=new + path)
                if path.endswith("/publication-decisions"):
                    forwarded.append(response.status)
                route.fulfill(response=response)

            page.route("**/api/**", forward)
            card.get_by_role("button", name="この段階を承認").click()
            expect(page.get_by_role("region", name="完了", exact=True)).to_contain_text("旧画面で判断")
            assert forwarded == [200]
            assert len(history(current, asset, admin)) == trace[-1]["history"]
        browser.close()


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
