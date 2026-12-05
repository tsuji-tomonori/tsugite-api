"""ポータルの業務E2Eで画面とAPIの通信を記録する。"""

from urllib.parse import urlsplit

import pytest


@pytest.fixture(autouse=True)
def screen_traffic_evidence(monkeypatch, request):
    """各業務E2Eで観測した画面・メソッド・APIテンプレートと照合結果を証跡に残す。"""
    if request.path.parent.name != "browser":
        yield
        return

    from playwright.sync_api import Page

    from tests.support.screen_traffic import classify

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
