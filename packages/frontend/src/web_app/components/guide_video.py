"""入力中の画面を維持したまま、該当する業務手順を動画で確認する。"""

import asyncio
from typing import Any

from apis import client, guide_videos
from content.button_style import button_classes
from content.guide_videos import CHAPTERS, TITLES, eligible, matches
from content.input_rules import input_rule
from js import document, window
from puepy import t


def element(name: str) -> Any:
    """再生ダイアログ内の要素を識別子の末尾で引く。"""
    return document.getElementById("guide-video-" + name)


def choices(name: str, labels: list[str]) -> None:
    """表示中の選択肢を新しい業務名または時刻付きの手順に置き換える。"""
    menu = element(name)
    menu.replaceChildren()
    for label in labels:
        option = document.createElement("option")
        option.textContent = label
        menu.appendChild(option)


class Player:
    """一つのダイアログで読み込んでいる版と一時URLを管理する。"""

    def __init__(self) -> None:
        self.serial = 0
        self.source = ""
        self.generation = ""
        self.trigger: Any = None
        self.options: list[tuple[dict[str, Any], int]] = []

    def clear(self) -> None:
        """読み込みを無効にし、映像・字幕・一時URLを解放する。"""
        self.serial += 1
        if self.source:
            video = element("media")
            if video:
                video.pause()
                video.removeAttribute("src")
                video.load()
                if video.textTracks.length:
                    track = window.Reflect.get(video.textTracks, "0")
                    track.mode = "hidden"
                    while track.cues.length:
                        track.removeCue(window.Reflect.get(track.cues, "0"))
            window.URL.revokeObjectURL(self.source)
            self.source = ""
        element("body").hidden = True
        choices("steps", [])
        element("caption").textContent = ""

    def close(self, event: Any = None) -> None:
        """閉じる、画面移動、ログアウトのどの経路でも残った再生状態を破棄する。"""
        if self.trigger is None:
            return
        if event:
            event.preventDefault()
        self.clear()
        self.options = []
        choices("titles", [])
        self.generation = ""
        element("dialog").close()
        if event and self.trigger.isConnected:
            self.trigger.focus()
        self.trigger = None

    def open(self, trigger: Any, edition: str, step: str, route: str) -> None:
        """元の入力を残したままダイアログを開き、この画面に対応する動画を探す。"""
        self.trigger = trigger
        self.serial += 1
        element("message").textContent = "手順を確認中…"
        element("choice").hidden = True
        element("fallback").hidden = True
        element("dialog").showModal()
        element("close").focus()
        asyncio.ensure_future(self.find(self.serial, edition, step, route))

    def failed(self, message: str = guide_videos.UNAVAILABLE) -> None:
        """再生できない場合も文章と画面例で操作を続けられるように案内する。"""
        self.clear()
        element("message").textContent = message
        element("fallback").hidden = False

    async def find(self, serial: int, edition: str, step: str, route: str) -> None:
        """本人が視聴できる索引を読み、手順または画面に一致する候補を並べる。"""
        try:
            data = await guide_videos.library()
            if self.serial != serial:
                return
            self.options = matches(data["movies"], edition, step, route)
            if not self.options:
                self.failed(
                    "この画面で視聴できる動画はありません。使い方ガイドで目的別の手順を確認できます。"
                )
                return
            self.generation = data["generation"]
            choices("titles", [TITLES[m["edition"]] for m, _ in self.options])
            element("choice").hidden = len(self.options) < 2
            self.select_movie()
        except Exception:
            if self.serial == serial:
                self.failed()

    def select_movie(self, event: Any = None) -> None:
        """候補から選んだ業務の映像に切り替える。"""
        self.clear()
        movie, start = self.options[element("titles").selectedIndex]
        element("fallback").hidden = True
        asyncio.ensure_future(self.load(self.serial, movie, start))

    async def load(self, serial: int, movie: dict[str, Any], start: int) -> None:
        """閉じた後や別の動画を選んだ後に届いた応答は描画しない。"""
        token = client.store.getItem("access")

        def progress(n: int) -> bool:
            if serial != self.serial:
                return False
            if not token or token != client.store.getItem("access"):
                self.failed()
                return False
            element("message").textContent = f"動画を読み込み中… {n}/{movie['parts']}"
            return True

        try:
            blob = await guide_videos.download(movie, self.generation, progress)
            if blob is None or not progress(movie["parts"]):
                return
            self.source = window.URL.createObjectURL(blob)
            video = element("media")
            video.src = self.source
            video.currentTime = start / 1000
            video.playbackRate = 1
            element("speed").value = "1"
            track = (
                window.Reflect.get(video.textTracks, "0")
                if video.textTracks.length
                else video.addTextTrack("captions", "日本語", "ja")
            )
            track.mode = "hidden"
            labels = []
            cues = movie["cues"]
            for i, cue in enumerate(cues):
                end = cues[i + 1]["start_ms"] if i + 1 < len(cues) else movie["duration_ms"]
                track.addCue(window.VTTCue.new(cue["start_ms"] / 1000, end / 1000, cue["caption"]))
                seconds = cue["start_ms"] // 1000
                labels.append(
                    f"{seconds // 60}:{seconds % 60:02}　第{cue['chapter']}編　{cue['caption']}"
                )
            choices("steps", labels)
            element("message").textContent = TITLES[movie["edition"]]
            element("body").hidden = False
            self.position()
        except Exception:
            if self.serial == serial:
                self.failed()

    def position(self, event: Any = None) -> None:
        """再生時刻に合わせ、映像の下にある字幕と手順の選択を更新する。"""
        if not self.source:
            return
        video = element("media")
        cues = self.options[element("titles").selectedIndex][0]["cues"]
        for i in reversed(range(len(cues))):
            if cues[i]["start_ms"] <= round(video.currentTime * 1000):
                element("steps").selectedIndex = i
                element("caption").textContent = cues[i]["caption"]
                break

    def seek(self, event: Any) -> None:
        """選択した手順の先頭に再生位置を移す。"""
        movie, _ = self.options[element("titles").selectedIndex]
        element("media").currentTime = movie["cues"][event.target.selectedIndex]["start_ms"] / 1000
        self.position()

    def error(self, event: Any) -> None:
        """映像の読み取りエラーが現在の動画に生じたときに代替案内を表示する。"""
        if self.source and event.target.error:
            self.failed()


player = Player()


def speed(event: Any) -> None:
    """選択した倍率を再生中の動画に適用する。"""
    element("media").playbackRate = float(event.target.value)


def keyboard(event: Any) -> None:
    """動画にフォーカスがあるときは左右キーで移動し、スペースで再生・停止する。"""
    video = event.currentTarget
    if event.key in ("ArrowLeft", "ArrowRight"):
        event.preventDefault()
        video.currentTime = max(0, video.currentTime + (5 if event.key == "ArrowRight" else -5))
    elif event.key == " " and not event.repeat:
        event.preventDefault()
        if video.paused:
            video.play()
        else:
            video.pause()


def video_button(
    label: str, *, user: dict[str, Any], edition: str = "", step: str = "", route: str = ""
) -> None:
    """索引への解決はボタンを押したときだけ行う。"""
    if step:
        edition = CHAPTERS[step]
    if edition and not eligible(user, edition):
        return

    def open_video(event: Any) -> None:
        event.preventDefault()
        player.open(event.currentTarget, edition, step, route)

    t.button(
        label,
        type="button",
        classes=button_classes("view"),
        aria_haspopup="dialog",
        data_video_step=step,
        on_click=open_video,
    )


def video_dialog() -> None:
    """再生、字幕、手順の選択と、取得できない場合の案内を共通化する。"""
    with t.dialog(id="guide-video-dialog", aria_label="操作動画", on_cancel=player.close):
        with t.div(classes="guide-video-heading"):
            t.strong(id="guide-video-message", role="status")
            t.button(
                "閉じる",
                id="guide-video-close",
                type="button",
                classes=button_classes("view"),
                on_click=player.close,
            )
        with t.label(id="guide-video-choice", hidden=True):
            t.span("この画面を使う業務")
            t.select(
                id="guide-video-titles",
                required=input_rule("guide-video-titles"),
                classes="form-control",
                on_change=player.select_movie,
            )
        with t.div(id="guide-video-body", hidden=True):
            t.video(
                id="guide-video-media",
                controls=True,
                playsinline=True,
                tabindex="0",
                aria_label="操作動画",
                on_timeupdate=player.position,
                on_seeked=player.position,
                on_keydown=keyboard,
                on_error=player.error,
            )
            t.p(id="guide-video-caption", lang="ja")
            with t.div(classes="guide-video-controls"):
                with t.label():
                    t.span("手順へ移動")
                    t.select(
                        id="guide-video-steps",
                        required=input_rule("guide-video-steps"),
                        classes="form-control",
                        on_change=player.seek,
                    )
                with t.label():
                    t.span("再生速度")
                    with t.select(
                        id="guide-video-speed",
                        required=input_rule("guide-video-speed"),
                        classes="form-control",
                        on_change=speed,
                    ):
                        for value in ("0.5", "0.75", "1", "1.25", "1.5", "2"):
                            t.option(value + "倍", value=value, selected=value == "1")
            t.p(
                "動画を選択してスペースで再生・停止、左右キーで5秒移動。Escで閉じます。", classes="muted"
            )
        with t.p(id="guide-video-fallback", hidden=True):
            t.a("使い方ガイドを開く", href="#/guide", on_click=lambda event: player.close())
