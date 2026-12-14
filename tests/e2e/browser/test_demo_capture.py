"""デモ動画が架空の画面だけを含み、不合格時に素材を残さないことを確かめる。"""

import os
import traceback

import pytest
from playwright.sync_api import sync_playwright

from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.demo_capture import DENIED, demo_recording
from tests.support.guide_pages import guide_page


@pytest.fixture
def browser():
    with (
        sync_playwright() as pw,
        pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None) as instance,
    ):
        yield instance


def test_demo_media(browser, tmp_path):
    """許可した実画面だけを複製し、入力値も途中の禁止画面も画像と動画に渡さない。"""
    with demo_recording(browser, tmp_path) as (page, capture):
        navigate(page, "APIカタログ")
        assert page.video is None
        capture()
        page.locator("#search").evaluate("(field, value) => field.value = value", "tsc_" + "a" * 64)
        capture()
        navigate(page, "APIキー")
        assert not list(tmp_path.iterdir())
    output = tmp_path / "demo-media"
    assert (output / "1.png").read_bytes() == (output / "2.png").read_bytes()
    assert (output / "preview.webm").read_bytes().startswith(b"\x1aE\xdf\xa3")
    assert (output / "captions.txt").read_text() == "APIカタログ\n" * 2


def test_demo_denies_unsafe_frames(browser, tmp_path, capfd):
    """禁止画面・認証欄・機密値・別セッションを拒み、先に通った素材も残さない。"""
    secret = "tsc_" + "b" * 64
    checked = []

    def run():
        with demo_recording(browser, tmp_path) as (page, capture):
            navigate(page, "APIカタログ")
            capture()
            for fragment in ("profile", "keys", "keys/create", "login", "unknown", "catalog?code=1"):
                page.evaluate("name => history.replaceState(null, '', '#/' + name)", fragment)
                with pytest.raises(ValueError, match=DENIED):
                    capture()
                checked.append(fragment)
            page.evaluate("history.replaceState(null, '', '#/catalog')")
            for tag in (
                '<input autocomplete="one-time-code">',
                '<img class="auth-qr">',
                '<code class="auth-key"></code>',
                '<code id="credential-value-secret"></code>',
                '<code id="credential-value-token"></code>',
                f"<span>{secret}</span>",
            ):
                page.locator("#app").evaluate(
                    "(root, tag) => root.insertAdjacentHTML('beforeend', tag)", tag
                )
                with pytest.raises(ValueError, match=DENIED):
                    capture()
                checked.append("機密欄")
                page.locator("#app").evaluate("root => root.lastChild.remove()")
            page.evaluate("value => sessionStorage.setItem('access', value)", secret)
            with pytest.raises(ValueError, match=DENIED):
                capture()
            checked.append("認証")

    with pytest.raises(ValueError, match=DENIED):
        run()
    assert len(checked) == 13
    assert not list(tmp_path.iterdir())
    assert secret not in "".join(capfd.readouterr())


def test_demo_failure_does_not_export(browser, request, tmp_path, monkeypatch):
    """操作失敗時の自動画像とガイド保存を止め、例外の認証値をテストログに渡さない。"""
    secret = "key-" + "b" * 32
    monkeypatch.setenv("TSUGITE_GUIDE_PAGES", str(tmp_path))
    monkeypatch.setattr("tests.support.screenshots.ROOT", tmp_path)
    reached = False

    def run():
        nonlocal reached
        with demo_recording(browser, tmp_path) as (page, capture):
            navigate(page, "APIカタログ")
            capture()
            guide_page(page.locator("h1"), "apply-1")
            with browser_evidence(request.node, "demo", page, page):
                reached = True
                raise AssertionError(secret)

    with pytest.raises(ValueError, match=DENIED) as failure:
        run()
    assert reached
    assert secret not in "".join(traceback.format_exception(failure.value))
    assert not list(tmp_path.iterdir())
