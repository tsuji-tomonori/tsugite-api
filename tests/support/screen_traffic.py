"""実際の通信を画面ルートとAPIテンプレートに正規化し、静的解析の候補と照合する。"""

from functools import cache
from urllib.parse import urlsplit

import pytest


@cache
def contract():
    from packages.tools.design.generate import catalog
    from packages.tools.design.screen_usage import screen_usage

    _, routes = catalog(True)
    _, candidates, _, _, _ = screen_usage(routes)
    return routes, candidates


def classify(page_url, outgoing):
    address, target = urlsplit(page_url), urlsplit(outgoing.url)
    if (address.scheme, address.netloc) != (target.scheme, target.netloc) or not target.path.startswith(
        "/api/"
    ):
        return None
    routes, candidates = contract()
    fragment = address.fragment.removeprefix("/").partition("?")[0] or "home"
    reported = outgoing.headers.get("x-tsugite-screen")
    if reported == "login":
        fragment = "ログイン"
    elif reported and reported != fragment.partition("/")[0]:
        fragment = reported
    method = outgoing.method
    screen = (
        fragment
        if fragment in candidates
        else max(
            (key for key in candidates if key.endswith("/") and fragment.startswith(key)),
            key=len,
            default="画面未特定",
        )
    )
    for (path, verb), (route, _) in routes.items():
        if verb == method and route.path_regex.fullmatch(target.path):
            if (path, verb) in candidates.get(screen, ()):
                kind = "画面の候補"
            elif any(
                (path, verb) in candidates[group]
                for group in ("ログイン後の共通操作", "ポータル起動", "ログイン")
            ):
                kind = "共通の候補"
            else:
                kind = "静的候補外"
            return screen, method, path, kind
    return screen, method, "未登録のAPI", "動的送信先"


@pytest.fixture(autouse=True)
def screen_traffic_evidence(monkeypatch, request):
    """各業務E2Eで観測した画面・メソッド・APIテンプレートと照合結果を証跡に残す。"""
    if request.path.parent.name != "browser":
        yield
        return

    from playwright.sync_api import Page

    observed = set()
    pages = set()
    original_goto = Page.goto

    def goto(page, url, **options):
        if page not in pages and urlsplit(url).hostname == "127.0.0.1":

            def observe(outgoing):
                if row := classify(page.url, outgoing):
                    observed.add(row)

            page.on("request", observe)
            pages.add(page)
        return original_goto(page, url, **options)

    monkeypatch.setattr(Page, "goto", goto)
    yield
    request.node.user_properties.extend(
        ("observation", f"通信照合　{screen} → {method} {path}（{kind}）")
        for screen, method, path, kind in sorted(observed)
    )
    outside = [
        row
        for row in observed
        if row[0].partition("/")[0] in {"departments", "projects", "attributes", "workspace"}
        and row[2].startswith(("/api/workspace", "/api/members", "/api/credential-limits"))
        and row[3] == "静的候補外"
    ]
    assert not outside, sorted(outside)
