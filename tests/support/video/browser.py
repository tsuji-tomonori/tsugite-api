"""操作動画の再生状態を、取得した時刻と日本語字幕に照らして検査する。"""

from playwright.sync_api import Page, expect


def verify_start(page: Page, chapter: str, start: int, caption: str):
    """自動再生せず、指定時刻の字幕と映像を読める状態で待つ。"""
    dialog = page.get_by_role("dialog", name="操作動画")
    expect(dialog).to_be_visible()
    expect(dialog.locator("#guide-video-message")).to_contain_text("第" + chapter + "編", timeout=90_000)
    media = dialog.locator("video")
    expect(media).to_be_visible()
    page.wait_for_function(
        """() => {
          const video = document.querySelector('#guide-video-media');
          return video.readyState >= 2 && !video.seeking;
        }"""
    )
    assert media.evaluate("v => v.paused && !v.autoplay && v.controls && !!v.videoWidth")
    assert abs(media.evaluate("v => v.currentTime * 1000") - start) < 100
    expect(dialog.locator("#guide-video-caption")).to_have_text(caption)
    assert media.evaluate(
        """(v, text) => v.textTracks[0].language === 'ja' &&
           Array.from(v.textTracks[0].activeCues).some(cue => cue.text === text)""",
        caption,
    )
    return media


def verify_denied(page: Page, revision: str, generation: str) -> None:
    """同じ利用者セッションで提供者と管理者の映像を直接取得できないことを確かめる。"""
    denied = page.evaluate(
        """async query => Promise.all(["09", "17"].map(async chapter => {
            const response = await fetch("/api/guide-videos/" + chapter + "?" + new URLSearchParams(query), {
                headers: {Authorization: "Bearer " + window.portalSession.getItem("access")}
            });
            return response.status;
        }))""",
        {"revision": revision, "generation": generation, "part": 0},
    )
    assert denied == [403, 403]
