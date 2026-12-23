"""Private, synthetic-only side harness; never run against a deployed endpoint."""
from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import importlib.metadata
import itertools
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
from playwright.sync_api import expect, sync_playwright

from tests.e2e.browser import test_ui_baseline as base
from tests.support.portal_server import serve_portal

ROOT = Path(os.environ["UI_COMPARE_ROOT"]).resolve()
REVISIONS = {
    "old": ("5f03bc527d8eede23c2a07e14e0b2d98a0d07ebc", "ff024c212dbca0bec43c9784ef94ac601603a462"),
    "new": (os.environ["UI_COMPARE_NEW_SHA"], os.environ["UI_COMPARE_NEW_TREE"]),
}
COUNT = 5
WIDTHS = (390, 1440)
ROLES = ("consumer", "admin")
DEAD_PROXY = "http://127.0.0.1:1"
WAIT = 30000
FIXTURE_FUNCTIONS = ("make_fixtures", "login", "journey", "ready", "home_samples", "visit")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dist_digest(root):
    """Hash the complete emitted distribution by sorted relative path and bytes."""
    dist = root / "packages/frontend/dist"
    items = [(p.relative_to(dist).as_posix(), digest(p)) for p in sorted(dist.rglob("*")) if p.is_file()]
    assert items
    return hashlib.sha256(json.dumps(items,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

def browser_frame(page):
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

def fixture_ast(path):
    functions = {node.name: ast.dump(node) for node in ast.parse(path.read_text()).body
                 if isinstance(node, ast.FunctionDef) and node.name in FIXTURE_FUNCTIONS}
    assert set(functions) == set(FIXTURE_FUNCTIONS)
    return functions

def environment(revision, out):
    repo = ROOT / revision
    # The backend interpreter can import only THIS revision's sources, never another checkout.
    paths = sorted((repo / "packages").glob("*/src"))
    prefixes = [repo, *paths]
    assert git(repo, "rev-parse", "HEAD") == REVISIONS[revision][0]
    assert git(repo, "rev-parse", "HEAD^{tree}") == REVISIONS[revision][1]
    assert not git(repo, "status", "--porcelain", "--untracked-files=no")
    with (out / f"{revision}.app-path").open("w") as log:
        env = {
            "PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "LANG": "C.UTF-8",
            "NO_PROXY": "localhost,127.0.0.1", "HTTP_PROXY": DEAD_PROXY, "HTTPS_PROXY": DEAD_PROXY,
            "PYTHONPATH": os.pathsep.join(map(str, prefixes)), "PYTHONNOUSERSITE": "1",
            "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(out / f"{revision}.db"),
        }
        subprocess.run([sys.executable, "-c",
                        "from pathlib import Path; import app; print(Path(app.__file__).resolve()); "
                        "assert Path(app.__file__).resolve().is_relative_to(Path.cwd())"],
                       cwd=repo, env=env, stdout=log, check=True)
    return repo, env

def watch(page, origin, result):
    phase = ["login"]
    def observe_request(req):
        url = urlsplit(req.url)
        if (url.scheme, url.netloc) != ("http", urlsplit(origin).netloc):
            if url.scheme in {"http", "https", "ws", "wss"}:
                result["errors"].append([phase[0], "non-local-request", url.scheme])
            return
        if phase[0] != "login" and url.path.startswith("/api/") and req.method not in {"GET", "HEAD", "OPTIONS"}:
            result["mutating_requests"].append([phase[0], req.method, url.path])
    def response_event(resp):
        if resp.status >= 400:
            result["errors"].append([phase[0], "http", resp.status, urlsplit(resp.url).path])
    page.on("request", observe_request)
    page.on("response", response_event)
    page.on("requestfailed", lambda req: result["errors"].append(
        [phase[0], "requestfailed", str(req.failure), urlsplit(req.url).path]))
    page.on("pageerror", lambda _: result["errors"].append([phase[0], "pageerror"]))
    page.on("console", lambda msg: result["errors"].append([phase[0], "console-error"]) if msg.type == "error" else None)
    return phase

def action(record, name, fn):
    mark = {"name": name, "status": "attempted"}
    record["actions"].append(mark)
    start = time.perf_counter_ns()
    try:
        fn()
        mark["status"] = "done"
    finally:
        mark["input_dispatch_ms"] = round((time.perf_counter_ns() - start) / 1e6, 2)

def content_error(page, result, phase):
    count = page.locator(".notice.error:visible").count()
    if count:
        result["errors"].append([phase, "visible-notice-error", count])

def search_result(response):
    url = urlsplit(response.url)
    return url.path == "/api/catalog-page" and parse_qs(url.query).get("q") == [base.PRODUCT]

def journey(page, role, result):
    steps = result["journey"]
    content = page.locator(".content")
    started = time.perf_counter_ns()
    try:
        if role == "consumer":
            action(steps, "open-catalog", lambda: content.get_by_role("link", name="APIカタログ", exact=True).click(timeout=WAIT))
            base.ready(page, "APIカタログ")
            content_error(page, result, "catalog")
            action(steps, "input-query-once", lambda: content.get_by_label("キーワードで検索").fill(base.PRODUCT, timeout=WAIT))
            with page.expect_response(search_result, timeout=WAIT) as response:
                action(steps, "search", lambda: content.get_by_role("button", name="検索", exact=True).click(timeout=WAIT))
            assert response.value.ok, "catalog search request failed"
            action(steps, "open-matching-product", lambda: content.get_by_role("link", name=base.PRODUCT, exact=True).click(timeout=WAIT))
            base.ready(page, base.PRODUCT)
            content_error(page, result, "product")
            action(steps, "open-unsubmitted-form", lambda: content.get_by_role("link", name="利用申請へ進む", exact=True).click(timeout=WAIT))
            base.ready(page, "利用申請")
        else:
            action(steps, "open-work-needed", lambda: content.get_by_role("link", name=re.compile(r"^要対応のタスク")).click(timeout=WAIT))
            base.ready(page, "タスクボード")
            content_error(page, result, "board")
            action(steps, "open-designated-inquiry", lambda: page.get_by_role("region", name="要対応", exact=True)
                   .get_by_role("button", name=re.compile(base.QUESTION)).click(timeout=WAIT))
            base.ready(page, "タスク詳細")
            expect(page.get_by_role("region", name="タスク詳細")).to_contain_text(base.QUESTION)
        browser_frame(page)
        steps["ready_ms"] = round((time.perf_counter_ns() - started) / 1e6, 2)
        steps["final_route"] = urlsplit(page.url).fragment.split("?")[0]
        steps["outcome"] = "ready"
        content_error(page, result, "journey-final")
    except Exception:
        steps["failed_ms"] = round((time.perf_counter_ns() - started) / 1e6, 2)
        raise

def keyboard_focus(page, target, steps, name):
    if target.evaluate("el => el === document.activeElement"):
        return
    for _ in range(50):
        action(steps, "Tab:" + name, lambda: page.keyboard.press("Tab"))
        if target.evaluate("el => el === document.activeElement"):
            return
    raise AssertionError("50-key focus budget exceeded: " + name)

def keyboard_journey(page, result):
    steps = result["journey"]
    content = page.locator(".content")
    started = time.perf_counter_ns()
    def focus_and_press(locator, name, key="Enter"):
        keyboard_focus(page, locator, steps, name)
        action(steps, key + ":" + name, lambda: page.keyboard.press(key))
    try:
        focus_and_press(content.get_by_role("link", name="APIカタログ", exact=True), "open-catalog")
        base.ready(page, "APIカタログ")
        query = content.get_by_label("キーワードで検索")
        keyboard_focus(page, query, steps, "query")
        action(steps, "input-query-once", lambda: page.keyboard.insert_text(base.PRODUCT))
        with page.expect_response(search_result, timeout=WAIT) as response:
            focus_and_press(content.get_by_role("button", name="検索", exact=True), "search")
        assert response.value.ok
        link = content.get_by_role("link", name=base.PRODUCT, exact=True)
        focus_and_press(link, "matching-product")
        base.ready(page, base.PRODUCT)
        # The app's own return affordance is fixed before the run.
        back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
        focus_and_press(back, "ui-provider-independent-list-return")
        base.ready(page, "APIカタログ")
        browser_frame(page)
        steps["ready_ms"] = round((time.perf_counter_ns() - started) / 1e6, 2)
        steps["final_route"] = urlsplit(page.url).fragment.split("?")[0]
        steps["outcome"] = "ready"
        steps["query_preserved"] = query.input_value() == base.PRODUCT
        steps["product_visible"] = link.is_visible()
        steps["focus_restored_to_product"] = link.is_visible() and link.evaluate("el => el === document.activeElement")
        content_error(page, result, "keyboard-final")
    except Exception:
        steps["failed_ms"] = round((time.perf_counter_ns() - started) / 1e6, 2)
        raise

def sample(browser, origin, users, revision, role, width, index, order, keyboard):
    with browser.new_context(viewport={"width": width, "height": 900}, color_scheme="light",
                             locale="ja-JP", service_workers="block") as context:
        page = context.new_page()
        page.set_default_timeout(WAIT)
        result = dict(revision=revision, role=role, width=width, repeat=index + 1, order=order,
                      home={}, journey={"actions": [], "outcome": "not-ready"}, errors=[], mutating_requests=[])
        phase = watch(page, origin, result)
        try:
            base.login(page, origin, role, users[role])
            if not keyboard:
                cdp = context.new_cdp_session(page)
                cdp.send("Network.enable")
                cdp.send("Network.clearBrowserCache")
                for cache in ("cold", "warm"):
                    phase[0] = cache
                    page.reload(wait_until="commit", timeout=WAIT)
                    base.ready(page, "ホーム")
                    expect(page.locator(".content h1")).to_have_count(1)
                    browser_frame(page)
                    perf = page.evaluate("""() => {
                      const n = performance.getEntriesByType('navigation')[0];
                      const vendor = performance.getEntriesByType('resource').filter(
                          x => x.name.includes('/vendor/'));
                      return {ready_ms: performance.now(), navigation_type: n.type,
                              vendor_transferred: vendor.reduce((s, x) => s + x.transferSize, 0),
                              vendor_from_cache: vendor.filter(x => !x.transferSize).length,
                              vendor_entries: vendor.length};
                    }""")
                    assert perf["navigation_type"] == "reload" and perf["ready_ms"] > 0
                    result["home"][cache] = perf
                    content_error(page, result, cache)
                cdp.detach()
            phase[0] = "keyboard" if keyboard else "journey"
            (keyboard_journey(page, result) if keyboard else journey(page, role, result))
        except Exception as ex:
            # No response bodies, query strings, cookies, tokens or credentials in output.
            summary = str(ex).splitlines()[0] if str(ex) else ""
            result["errors"].append([phase[0], type(ex).__name__, summary])
        if result["mutating_requests"]:
            result["errors"].append([phase[0], "unexpected-data-write", len(result["mutating_requests"])])
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyboard", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    # Validate the code governing the tested work is unchanged, not just the lockfile.
    files = {rev: ROOT / rev / "tests/e2e/browser/test_ui_baseline.py" for rev in REVISIONS}
    old_functions, new_functions = fixture_ast(files["old"]), fixture_ast(files["new"])
    assert all(old_functions[name] == new_functions[name] for name in FIXTURE_FUNCTIONS if name != "make_fixtures")
    assert Path(base.__file__).resolve() == files["old"].resolve()
    assert len({digest(ROOT / rev / "uv.lock") for rev in REVISIONS}) == 1
    binpath = Path(os.environ["CHROMIUM_PATH"]).resolve()
    config = dict(pairs_per_profile=COUNT, viewport_height=900, scheme="light", locale="ja-JP",
                  mode="keyboard" if args.keyboard else "primary",
                  launcher_playwright=importlib.metadata.version("playwright"),
                  platform=platform.platform(), hostname=platform.node(),
                  available_cpu=sorted(os.sched_getaffinity(0)), python=platform.python_version(),
                  executable_sha256=digest(binpath), harness_sha256=digest(Path(__file__)),
                  probe_rules="same loopback; original fixture common to both, fresh DB/server/browser/context each trial; no data writes; AB/BA alternating, startup/fixture times excluded",
                  revisions={rev: {"source_sha": sha, "tree": tree, "baseline_test_sha256": digest(files[rev]),
                                    "lock_sha256": digest(ROOT / rev / "uv.lock"),
                                    "dist_app_sha256": digest(ROOT / rev / "packages/frontend/dist/app.py"),
                                    "dist_css_sha256": digest(ROOT / rev / "packages/frontend/dist/ui.css"),
                                    "dist_manifest_sha256": dist_digest(ROOT / rev)}
                             for rev, (sha, tree) in REVISIONS.items()})
    config["workflow_source_sha"] = os.environ["GITHUB_SHA"]
    config["workflow_sha256"] = digest(Path(os.environ["UI_COMPARE_WORKFLOW"]))
    config["summary_sha256"] = digest(Path(os.environ["UI_COMPARE_SUMMARY"]))
    config["run_id"] = os.environ["GITHUB_RUN_ID"]
    config["run_attempt"] = os.environ["GITHUB_RUN_ATTEMPT"]
    config["human_hesitation_misoperation_fatigue"] = "not measured; scripted synthetic comparison only"
    import tempfile
    combinations = [("consumer", 1440)] if args.keyboard else list(itertools.product(ROLES, WIDTHS))
    with sync_playwright() as p, (out / "samples.jsonl").open("w", buffering=1) as log:
        for index in range(COUNT):
            for position, (role, width) in enumerate(combinations):
                order = ("old", "new") if (index + position) % 2 == 0 else ("new", "old")
                pair_failed = False
                for number, rev in enumerate(order, 1):
                    with tempfile.TemporaryDirectory(prefix="trial-", dir=ROOT) as tmp:
                        trial = Path(tmp)
                        repo, env = environment(rev, trial)
                        with (trial / "server.log").open("w") as server_log:
                            with serve_portal(env, log=server_log, root=repo) as origin:
                                fixture_start = time.perf_counter()
                                with httpx.Client(base_url=origin, trust_env=False) as api:
                                    users, cases = base.make_fixtures(api)
                                config["revisions"][rev]["fixture_roles"] = sorted(users)
                                config["revisions"][rev]["seed_route_count_used"] = len(cases)
                                fixture_seconds = round(time.perf_counter() - fixture_start, 2)
                                with p.chromium.launch(executable_path=str(binpath), args=[
                                    "--no-zygote","--disable-gpu","--disable-background-networking",
                                    "--proxy-server="+DEAD_PROXY,"--proxy-bypass-list=127.0.0.1;localhost"]) as browser:
                                    config["browser"] = "Chromium " + browser.version
                                    row = sample(browser, origin, users, rev, role, width, index, number, args.keyboard)
                                row["fixture_seconds_unmeasured"] = fixture_seconds
                        print(json.dumps(row,ensure_ascii=False),file=log)
                        print(rev, role, width, index+1,row["journey"]["outcome"],len(row["errors"]),flush=True)
                        (out / "environment.json").write_text(json.dumps(config,ensure_ascii=False,indent=2)+"\n")
                        if row["journey"]["outcome"] != "ready" or row["errors"]:
                            pair_failed = True
                            print("FAILED TRIAL", json.dumps(row["errors"],ensure_ascii=False),flush=True)
                if pair_failed:
                    raise SystemExit("paired trial failed; retained partial results, not a valid full comparison")
                if index == 0 and position == 0:
                    print("FIRST PAIR SUCCESS",flush=True)

if __name__ == "__main__":
    main()
