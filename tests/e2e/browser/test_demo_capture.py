"""デモ動画が架空の画面だけを含み、不合格時に素材を残さないことを確かめる。"""

import os
import traceback

import pytest
from playwright.sync_api import sync_playwright

from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.demo_capture import DENIED, demo_recording
from tests.support.guide_pages import guide_page
from tests.support.screenshots import capture_image


@pytest.fixture
def browser():
    with (
        sync_playwright() as pw,
        pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None) as instance,
    ):
        yield instance


def verify_media(browser, tmp_path):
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
    return len(list(output.glob("*.png"))), (output / "preview.webm").stat().st_size


def verify_denials(browser, tmp_path, capfd):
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
    return len(checked)


def verify_failure(browser, request, tmp_path, monkeypatch):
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


def test_demo_capture(browser, request, tmp_path, monkeypatch, capfd):
    """隔離デモで認証値や禁止画面を除外し、失敗時は素材を残さず、判定結果だけを報告する。"""
    images, size = verify_media(browser, tmp_path)
    with monkeypatch.context() as isolated:
        failure = tmp_path / "failure"
        failure.mkdir()
        verify_failure(browser, request, failure, isolated)
    denied = tmp_path / "denied"
    denied.mkdir()
    rejected = verify_denials(browser, denied, capfd)
    remaining = sum(1 for folder in (failure, denied) for path in folder.rglob("*") if path.is_file())
    assert remaining == 0
    with browser.new_context(offline=True) as context:
        report = context.new_page()
        report.set_content(
            '<main lang="ja" style="width:480px;padding:24px;font:18px/1.7 sans-serif">'
            f"<h1>デモ撮影の検証結果</h1><p>入力前後で一致した画像　{images}枚</p>"
            f"<p>検査済みの録画　{size} バイト</p><p>撮影を拒否した条件　{rejected}件</p>"
            f"<p>拒否・失敗時に残ったファイル　{remaining}件</p></main>"
        )
        capture_image(
            request.node, "reports", report.locator("main"), "demo-check", "デモ撮影の検証結果"
        )


def test_apply_demo(browser, request, tmp_path, monkeypatch):
    """ガイドの全5手順を2経路で確認し、実際の承認結果を変えると映像も字幕も残さない。"""
    from tests.support import demo_apply

    for mode, method, outcome in (
        ("manual", "キーワード", "検証 · 承認待ち"),
        ("auto", "タグ", "本番 · 利用中"),
    ):
        base = tmp_path / mode
        base.mkdir()
        captions = demo_apply.record(browser, base, mode == "auto")
        output = base / "demo-media"
        assert len(captions) == len(list(output.glob("*.png"))) == 6
        assert method in captions[0]
        assert outcome in captions[-1]
        assert (output / "captions.txt").read_text().splitlines() == [
            "APIカタログ",
            "APIの詳細",
            "APIの詳細",
            "利用申請",
            "利用申請",
            "自分の申請",
        ]
    original = demo_apply.check_response
    observed = []

    def wrong_result(data, path, automatic):
        observed.append(data["status"])
        return original({**data, "status": "approved"}, path, automatic)

    monkeypatch.setattr(demo_apply, "check_response", wrong_result)
    denied = tmp_path / "denied"
    denied.mkdir()
    with pytest.raises(ValueError, match=DENIED):
        demo_apply.record(browser, denied, False)
    assert observed == ["pending"]
    assert not list(denied.iterdir())
    with browser.new_context(offline=True) as context:
        report = context.new_page()
        report.set_content(
            '<main lang="ja" style="width:480px;padding:24px;font:18px/1.7 sans-serif">'
            "<h1>第04編　利用申請の撮影検査</h1>"
            "<p>キーワード検索：検証で承認待ち</p><p>タグ検索：本番で利用中</p>"
            "<p>結果差し替え時の素材：0件</p></main>"
        )
        capture_image(
            request.node, "reports", report.locator("main"), "apply-demo-check", "利用申請の撮影検査"
        )
