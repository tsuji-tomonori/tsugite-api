"""デモ動画が架空の画面だけを含み、不合格時に素材を残さないことを確かめる。"""

import hashlib
import json
import os
import struct
import traceback
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import pytest
from playwright.sync_api import sync_playwright

from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.demo_capture import DENIED, demo_recording
from tests.support.guide_pages import guide_page
from tests.support.portal_server import ROOT
from tests.support.screenshots import capture_image, source_sha


@pytest.fixture
def browser():
    with (
        sync_playwright() as pw,
        pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None) as instance,
    ):
        yield instance


# 録画処理・疑似操作の実ファイル名と demo_recording の生成先に限定する。
RECORDING_ONLY = {
    "captions.txt",
    "preview.webm",
    "demo_capture.py",
    "demo_apply.py",
    "demo_metadata.py",
    "test_demo_capture.py",
}


def recording_release_entries(paths: set[str]) -> set[str]:
    """録画専用資材の実名と、撮影出力のディレクトリを配布項目から抽出する。"""
    return {
        path
        for path in paths
        if (entry := PurePosixPath(path)).name in RECORDING_ONLY or "demo-media" in entry.parts
    }


def verify_frontend_distribution(tmp_path: Path) -> int:
    """本番と同じ静的配布物には、動画の字幕・媒体・疑似操作スクリプトが含まれない。"""
    dist = Path(os.getenv("FRONTEND_DIST", ROOT / "packages/frontend/dist"))
    positives = {"index.html", "portal-session.js", "portal-ux.js", "guide-reference/apply.html"}
    files = {file.relative_to(dist).as_posix() for file in dist.rglob("*") if file.is_file()}
    assert positives <= files, "[demo-release-produced] 正規の本体とガイド参照を確認する"
    configuration = json.loads((dist / "pyscript.json").read_bytes())
    with ZipFile(dist / "portal.zip") as bundle:
        files.update(bundle.namelist())
    entries = files | configuration["files"].keys() | set(configuration["files"].values())
    assert not (found := recording_release_entries(entries)), (
        f"[demo-release-recording] 製品配布に録画専用資材が含まれます: {sorted(found)}"
    )

    # 実機向け配布物を変更せず、実際の録画ファイル名と置き場の陰性対照を試す。
    misplaced = {
        "captions.txt",
        "preview.webm",
        "demo-media/1.png",
        "demo-media/example/manifest.json",
        "demo_capture.py",
        "demo_apply.py",
        "support/demo_metadata.py",
        "test_demo_capture.py",
    }
    for path in positives | misplaced:
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("合成のファイル", encoding="utf-8")
    sample = {file.relative_to(tmp_path).as_posix() for file in tmp_path.rglob("*") if file.is_file()}
    assert recording_release_entries(sample) == misplaced
    assert recording_release_entries({"/demo_apply.py", "./demo-media/example/1.png"}) == {
        "/demo_apply.py",
        "./demo-media/example/1.png",
    }
    return len(misplaced)


def verify_media(browser, tmp_path):
    """許可した実画面だけを複製し、入力値も途中の禁止画面も画像と動画に渡さない。"""
    with demo_recording(browser, tmp_path) as (page, capture):
        navigate(page, "APIカタログ")
        assert page.video is None
        capture()
        with capture.operation("apply-1", "input", page.locator("#search")):
            assert capture.run is None and not capture.images
        page.locator("#search").evaluate("(field, value) => field.value = value", "tsc_" + "a" * 64)
        capture()
        navigate(page, "APIキー")
        assert not list(tmp_path.iterdir())
    output = tmp_path / "demo-media"
    assert not list(output.rglob("manifest.json"))
    assert (output / "1.png").read_bytes() == (output / "2.png").read_bytes()
    assert (output / "preview.webm").read_bytes().startswith(b"\x1aE\xdf\xa3")
    assert (output / "captions.txt").read_text() == "APIカタログ\n" * 2
    return len(list(output.glob("*.png"))), (output / "preview.webm").stat().st_size


def verify_denials(browser, tmp_path, capfd):
    """禁止画面・認証欄・機密値・別セッションを拒み、先に通った素材も残さない。"""
    secret = "tsc_" + "b" * 64
    checked = []

    def run():
        with demo_recording(browser, tmp_path, operations=True, scale=2) as (page, capture):
            navigate(page, "APIカタログ")
            capture()
            page.set_viewport_size({"width": 320, "height": 640})
            search = page.locator("#search")
            with capture.operation("apply-1", "input", search):
                search.fill("棚卸し")
                assert search.input_value() == "棚卸し"
                page.set_viewport_size({"width": 390, "height": 844})
            (step,) = capture.steps
            assert step.before.pixels == (640, 1280) and step.after.pixels == (780, 1688)
            assert step.before.live != step.after.live
            assert step.before.target != step.after.target
            assert all(item.metadata()["highlight"] for item in (step.before, step.after))
            with pytest.raises(ValueError, match=DENIED):
                with capture.operation("apply-1", "input", search):
                    search.fill(secret)
            assert len(capture.images) == 3
            with pytest.raises(ValueError, match=DENIED):
                with capture.operation("apply-1", "input", search):
                    raise AssertionError("禁止入力のある画面で操作を開始した")
            assert len(capture.images) == 3
            search.fill("")
            for fragment in ("profile", "keys", "keys/create", "login", "unknown", "catalog?code=1"):
                page.evaluate("name => history.replaceState(null, '', '#/' + name)", fragment)
                with pytest.raises(ValueError, match=DENIED):
                    capture()
                with pytest.raises(ValueError, match=DENIED):
                    capture._image(search)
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
                with pytest.raises(ValueError, match=DENIED):
                    capture._image(search)
                checked.append("機密欄")
                page.locator("#app").evaluate("root => root.lastChild.remove()")
            page.evaluate("value => sessionStorage.setItem('access', value)", secret)
            with pytest.raises(ValueError, match=DENIED):
                capture()
            with pytest.raises(ValueError, match=DENIED):
                capture._image(search)
            assert len(capture.images) == 3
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
    blocked = verify_frontend_distribution(tmp_path / "distribution-check")
    with browser.new_context(offline=True) as context:
        report = context.new_page()
        report.set_content(
            '<main lang="ja" style="width:480px;padding:24px;font:18px/1.7 sans-serif">'
            f"<h1>デモ撮影の検証結果</h1><p>入力前後で一致した画像　{images}枚</p>"
            f"<p>検査済みの録画　{size} バイト</p><p>撮影を拒否した条件　{rejected}件</p>"
            f"<p>拒否・失敗時に残ったファイル　{remaining}件</p>"
            f"<p>製品配布物の混入検査　合格（負例{blocked}件を検出）</p></main>"
        )
        capture_image(
            request.node, "reports", report.locator("main"), "demo-check", "デモ撮影の検証結果"
        )


def verify_operations(output, search_action):
    """手順ごとに再取得した前後画像、実画面の時刻、消失後の扱いを出力ファイルと照合する。"""
    (path,) = output.glob("*/manifest.json")
    manifest = json.loads(path.read_text())
    run = manifest["run_id"]
    assert path.parent.name == run
    assert manifest["commit"] == source_sha() and manifest["role"] == "consumer"
    steps = manifest["steps"]
    assert list(dict.fromkeys(row["step_id"] for row in steps)) == [f"apply-{i}" for i in range(1, 6)]
    search = [row["action"] for row in steps if row["step_id"] == "apply-1"]
    assert search == [search_action, "keyboard"], "[apply-direct-search] 初期表示の条件から検索する"
    assert {row["action"] for row in steps} == {"input", "select", "keyboard", "click"}
    assert all(row["passed"] and row["before"]["highlight"] for row in steps)
    assert all(row["before"]["source_css"] for row in steps)
    assert steps[-1]["after"]["source_css"] is None
    assert not steps[-1]["after"]["highlight"]
    frames = [row[phase] for row in steps for phase in ("before", "after")]
    assert len(frames) == len(list(path.parent.rglob("*.png")))
    previous = -1
    for n, frame in enumerate(frames, 1):
        assert frame["at_us"] > previous
        previous = frame["at_us"]
        assert frame["image"] == f"{run}/demo-media/{n}.png"
        image = (output / frame["image"]).read_bytes()
        assert hashlib.sha256(image).hexdigest() == frame["sha256"]
        width, height = struct.unpack(">II", image[16:24])
        assert [width, height] == frame["pixels"] == frame["viewport"] == [390, 844]
        if frame["highlight"]:
            x, y, w, h = frame["target_px"]
            assert 0 <= x < x + w <= width and 0 <= y < y + h <= height
        else:
            assert frame["target_css"] is frame["target_px"] is None
    return run, len(steps)


def test_apply_demo(browser, request, tmp_path, monkeypatch):
    """ガイドの全5手順を2経路で確認し、実際の承認結果を変えると映像も字幕も残さない。"""
    from tests.support import demo_apply

    runs = {}
    for mode, method, search_action, outcome in (
        ("manual", "キーワード", "input", "検証 · 承認待ち"),
        ("auto", "タグ", "select", "本番 · 利用中"),
    ):
        base = tmp_path / mode
        base.mkdir()
        captions = demo_apply.record(browser, base, mode == "auto")
        output = base / "demo-media"
        assert len(captions) == len(list(output.glob("*.png"))) == 6
        runs[mode] = verify_operations(output, search_action)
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
    assert runs["manual"][0] != runs["auto"][0]
    assert runs["manual"][1] == runs["auto"][1]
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
            f"<p>操作前後の画像照合：手動審査 {runs['manual'][1]} 組、自動承認 {runs['auto'][1]} 組</p>"
            "<p>結果差し替え時の素材：0件</p></main>"
        )
        capture_image(
            request.node, "reports", report.locator("main"), "apply-demo-check", "利用申請の撮影検査"
        )
