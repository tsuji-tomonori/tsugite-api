"""動画の撮影可否、合格した試験との対応と、編集後の配布物の破損検出を検証する。"""

import json
import struct
from hashlib import sha256
from xml.etree import ElementTree

import pytest

from tests.support.demo_metadata import DemoFrame, DemoRun
from tests.support.video.capture import caption_matches_screen, check_demo, safe_text
from tests.support.video.evidence import verified
from tests.support.video.plan import program
from tests.support.video.verify import SUFFIXES, verify_files

COMMIT = "b" * 40


def test_video_rejects_failed_skipped_and_mixed_results(tmp_path):
    """試験・手順の欠落や重複、失敗、別コミットと別実行の画像を編集対象にしない。"""
    root = tmp_path / ("1" * 32)
    root.mkdir()
    shot = next(s for s in program() if s.key == "apply-1")
    run = DemoRun(COMMIT, shot.role)
    image = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", 1440, 844) + bytes(9)
    path = root / f"{shot.key}.png"
    path.write_bytes(image)
    rect = (14, 20, 60, 55)
    frame = DemoFrame(run, 1, (1440, 844), (1440, 844), rect, 900, rect, sha256(image).hexdigest())
    row = {
        **frame.metadata(),
        "key": shot.key,
        "session": run.run_id.hex,
        "theme": shot.theme,
        "kind": "input",
        "role": shot.role,
        "source": shot.source,
        "route": shot.route,
        "run": root.name,
        "commit": COMMIT,
    }
    row.pop("image")

    def report(*rows, status="", commit=COMMIT, repeat=1):
        suite = ElementTree.Element("testsuite")
        for _ in range(repeat):
            case = ElementTree.SubElement(suite, "testcase")
            props = ElementTree.SubElement(case, "properties")
            for name, value in (("nodeid", shot.node), ("source_commit", commit)):
                ElementTree.SubElement(props, "property", name=name, value=value)
            for data in rows:
                ElementTree.SubElement(props, "property", name="video_shot", value=json.dumps(data))
            if status:
                ElementTree.SubElement(case, status)
        ElementTree.ElementTree(suite).write(root / "part0.xml")

    def rejected():
        try:
            verified(root, (shot,), COMMIT)
        except ValueError:
            return
        raise AssertionError("[video-evidence] 不正な試験結果を採用しました")

    report(row)
    assert verified(root, (shot,), COMMIT)[shot.key]["target_px"] == list(rect)
    for status in ("skipped", "failure", "error"):
        report(row, status=status)
        rejected()
    report(row, repeat=2)
    rejected()
    report(row, commit="d" * 40)
    rejected()
    report(row, row)
    rejected()
    report()
    rejected()
    for key, value in (
        ("commit", "a" * 40),
        ("run", "0" * 32),
        ("role", "provider"),
        ("route", "keys"),
        ("key", "apply-2"),
        ("target_px", [0, 0, 1, 1]),
        ("theme", "dark"),
    ):
        report({**row, key: value})
        rejected()
    report(row)
    path.write_bytes(image + b"!")
    rejected()
    path.unlink()
    rejected()


def test_video_rejects_live_configuration_and_secrets(tmp_path):
    """新規の隔離DB以外と、タグ分割や符号化で表示される認証情報を撮影前に拒否する。"""
    run = tmp_path / "work"
    db = run / "db" / "demo.db"
    db.parent.mkdir(parents=True)
    env = {"DATABASE_URL": f"sqlite:///{db}", "TSUGITE_DEMO": "1"}
    check_demo(env, run)
    for change in (
        {"TSUGITE_DEMO": "0"},
        {"AWS_LAMBDA_FUNCTION_NAME": "public"},
        {"DATABASE_URL": f"sqlite:///{tmp_path}/other.db"},
        {"HUB_SETTINGS_PARAMETER": "live"},
        {"DATABASE_URL": "postgresql://example.invalid"},
    ):
        with pytest.raises(ValueError, match="隔離デモ"):
            check_demo({**env, **change}, run)
    config = db.parent / "settings.json"
    config.write_text(
        json.dumps({"targets": {"demo": {"kind": "https", "address": "https://example.invalid"}}})
    )
    with pytest.raises(ValueError, match="隔離デモ"):
        check_demo({**env, "HUB_SETTINGS_FILE": str(config)}, run)
    db.touch()
    with pytest.raises(ValueError, match="隔離デモ"):
        check_demo(env, run)
    assert safe_text("［APIキーを発行］を押します。")
    for text in (
        "tsc_" + "a" * 64,
        "key-" + "b" * 32,
        "Bearer " + "c" * 32,
        "otp<span>auth</span>://example.invalid",
        "otpauth%3A%2F%2F",
        "A" * 16,
        "<p>tsc_" + ("d" * 15) + "</p><p>" + ("d" * 49) + "</p>",
    ):
        assert not safe_text(text), "[video-secret] 認証情報を検出できません"


def test_caption_controls_belong_to_the_current_shot():
    """更新前に表示された操作名や属性だけに残る名前を、結果画面の操作として案内できない。"""
    before = '<button>既読に<span>する</span></button><input aria-label="通知の検索">'
    after = '<p class="既読にする">既読</p><input aria-label="通知の検索">'
    action = "［通知の検索］で探し、［既読にする］を押します。"
    assert caption_matches_screen(action, before)
    assert caption_matches_screen("「既読」を確認します。", after)
    assert caption_matches_screen(
        "［API 名］と［A&B］", '<label>API名</label><input placeholder="A&amp;B">'
    )
    assert not caption_matches_screen(action, after), (
        "[video-scene-label] 結果画面にない操作を見逃しました"
    )


def test_video_distribution_rejects_corrupt_and_extra_files(tmp_path):
    """動画の同寸差し替え、字幕の欠落、未加工画像の混入を配布前に検出する。"""
    files = {}
    for suffix in SUFFIXES:
        name = "04" + suffix
        payload = suffix.encode()
        (tmp_path / name).write_bytes(payload)
        files[name] = {"bytes": len(payload), "sha256": sha256(payload).hexdigest()}
    (tmp_path / "index.json").touch()
    verify_files(tmp_path, files, {"04"})
    extra = tmp_path / "raw.png"
    extra.touch()
    with pytest.raises(ValueError, match="業務・字幕"):
        verify_files(tmp_path, files, {"04"})
    extra.unlink()
    (tmp_path / "04.mp4").write_bytes(b"xxxx")
    with pytest.raises(ValueError, match="業務・字幕"):
        verify_files(tmp_path, files, {"04"})
    (tmp_path / "04.mp4").write_bytes(b".mp4")
    (tmp_path / "04.ja.vtt").unlink()
    with pytest.raises(ValueError, match="業務・字幕"):
        verify_files(tmp_path, files, {"04"})
