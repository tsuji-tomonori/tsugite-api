"""合成カメラで室内の動画と姿勢記録の対応を検証する。"""

import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.support.screenshots import capture_image


def test_room_survey_export(request: pytest.FixtureRequest):
    """方角・傾き・通過地点を録画区間に対応付け、欠測を保った動画と計測値を保存できる。"""
    public = Path(__file__).resolve().parents[3] / "packages/frontend/public"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH") or None,
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
        )
        page = browser.new_page(viewport={"width": 820, "height": 1180})
        page.goto((public / "room-survey.html").as_uri())
        page.locator("#instructions summary").click()
        expect(page.locator("#instructions li").last).to_contain_text("動画と計測JSONを両方保存")
        page.get_by_label("撮影の開始地点").fill("玄関")
        page.get_by_label("映像に写る基準寸法").fill("ドアの内幅 82 cm")
        page.get_by_role("button", name="カメラとセンサーを準備").click()
        page.get_by_role("button", name="録画を開始").click()
        page.evaluate(
            """() => {
                for (const heading of [90, -1]) {
                    const event = new Event("deviceorientation");
                    Object.assign(event, {webkitCompassHeading: heading, webkitCompassAccuracy: 8,
                        alpha: 12, beta: 30, gamma: -15, absolute: false});
                    window.dispatchEvent(event);
                }
            }"""
        )
        expect(page.locator("#pitch")).to_have_text("30°")
        expect(page.locator("#heading")).to_have_text("—")
        page.get_by_label("部屋・出入口の名前").fill("廊下から居間")
        page.get_by_role("button", name="地点を記録").click()
        expect(page.locator("#clock")).not_to_have_text("00:00")
        page.get_by_role("button", name="録画を終了").click()
        movie = page.get_by_role("link", name="動画を保存")
        metadata = page.get_by_role("link", name="計測JSONを保存")
        with page.expect_download() as video_download:
            movie.click()
        video = video_download.value
        assert video.path().stat().st_size > 0
        with page.expect_download() as data_download:
            metadata.click()
        data = json.loads(data_download.value.path().read_bytes())
        assert data["id"] + ".json" == data_download.value.suggested_filename
        assert data["videoFile"] == video.suggested_filename
        assert data["videoFile"].startswith(data["id"] + ".")
        assert data["endReason"] == "user"
        assert (data["startPlace"], data["scaleReference"]) == ("玄関", "ドアの内幅 82 cm")
        samples = [s for s in data["samples"] if s["alphaDeg"] == 12]
        assert [s["magneticHeadingDeg"] for s in samples] == [90, None], "[survey-heading]"
        assert all((s["betaDeg"], s["gammaDeg"]) == (30, -15) for s in samples)
        (marker,) = data["markers"]
        assert marker["label"] == "廊下から居間"
        assert 0 <= samples[0]["tMs"] <= samples[1]["tMs"] <= marker["tMs"] <= data["durationMs"]
        capture_image(request.node, "room-survey", page, "survey-export", "動画と計測値の保存画面")
        page.get_by_role("button", name="保存を終えて次の撮影へ").click()
        expect(page.get_by_label("撮影の開始地点")).to_be_empty()
        expect(movie).to_be_hidden()
        browser.close()
