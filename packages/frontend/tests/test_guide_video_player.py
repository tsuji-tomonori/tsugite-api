"""動画取得時の照合、字幕と再生操作、閉じた後の非同期応答を検証する。"""

import asyncio
import sys
from base64 import b64encode
from collections import defaultdict
from collections.abc import Callable, Coroutine
from hashlib import sha256
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from test_required_guide import PortalModule

type Screen = tuple[Any, defaultdict[str, Mock], dict[str, Any], list[Coroutine[Any, Any, None]]]


def test_guide_video_download_requires_each_part_and_digest(
    portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """画面と異なる版、欠落・分割番号違い・内容違いを拒み、中断時は次の映像を要求しない。"""
    api = portal_module("apis.guide_videos")
    monkeypatch.setitem(sys.modules, "pyodide.ffi", SimpleNamespace(to_js=bytes))
    parts: list[bytes] = []
    browser = Mock()
    browser.Array.new.return_value = SimpleNamespace(push=parts.append)
    browser.Uint8Array.new.side_effect = bytes
    browser.Blob.new.side_effect = lambda _, options: (b"".join(parts), options.type)
    monkeypatch.setattr(api, "window", browser)
    request = AsyncMock(return_value={"revision": "b" * 40})
    monkeypatch.setattr(api.client, "request_object", request)
    with pytest.raises(ValueError, match="画面例"):
        asyncio.run(api.library())
    request.assert_not_called()
    monkeypatch.setattr(api.client, "guide_revision", "a" * 40)
    with pytest.raises(ValueError, match="画面例"):
        asyncio.run(api.library())
    request.return_value = {"revision": "a" * 40}
    assert asyncio.run(api.library()) == request.return_value
    request.assert_called_with("/guide-videos?revision=" + "a" * 40)
    movie = {"edition": "04", "parts": 2, "sha256": sha256(b"onetwo").hexdigest()}

    def chunk(n: int, value: bytes) -> dict[str, int | str]:
        return {"part": n, "content": b64encode(value).decode()}

    with pytest.raises(ValueError, match="画面例"):
        asyncio.run(api.download({**movie, "parts": 0}, "gen", lambda _: True))
    request.side_effect = [chunk(1, b"two")]
    with pytest.raises(ValueError, match="画面例"):
        asyncio.run(api.download(movie, "gen", lambda _: True))
    request.side_effect = [chunk(0, b"one"), chunk(1, b"wrong")]
    with pytest.raises(ValueError, match="画面例"):
        asyncio.run(api.download(movie, "gen", lambda _: True))
    request.reset_mock()
    request.side_effect = [chunk(0, b"one")]
    assert asyncio.run(api.download(movie, "gen", lambda n: n == 0)) is None
    assert request.await_count == 1
    browser.Blob.new.assert_not_called()
    parts.clear()
    request.side_effect = [chunk(0, b"one"), chunk(1, b"two")]
    assert asyncio.run(api.download(movie, "gen", lambda _: True)) == (b"onetwo", "video/mp4")
    request.assert_called_with("/guide-videos/04?revision=" + "a" * 40 + "&generation=gen&part=1")


@pytest.fixture
def screen(portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch) -> Screen:
    """再生中の画面とCognitoセッションをブラウザー境界で代替する。"""
    ui = portal_module("components.guide_video")
    queue: list[Coroutine[Any, Any, None]] = []
    nodes: defaultdict[str, Mock] = defaultdict(Mock)
    document = Mock()
    document.getElementById.side_effect = lambda name: nodes[name.removeprefix("guide-video-")]
    nodes["titles"].selectedIndex = 0
    nodes["media"].textTracks.length = 0
    window = Mock()
    window.URL.createObjectURL.return_value = "blob:local"
    track = nodes["media"].addTextTrack.return_value
    window.Reflect.get.side_effect = lambda collection, key: (
        track if collection is nodes["media"].textTracks else "cue"
    )
    track.cues.length = 1
    track.removeCue.side_effect = lambda cue: setattr(track.cues, "length", 0)
    monkeypatch.setattr(ui, "window", window)
    monkeypatch.setattr(ui, "document", document)
    monkeypatch.setattr(ui, "asyncio", SimpleNamespace(ensure_future=queue.append))
    monkeypatch.setattr(ui.client, "store", Mock())
    ui.client.store.getItem.return_value = "signed-in"
    movie = {
        "edition": "04",
        "duration_ms": 7500,
        "parts": 2,
        "cues": [
            {"start_ms": 0, "step": "apply-1", "route": "catalog", "chapter": "04", "caption": "検索"},
            {
                "start_ms": 2800,
                "step": "apply-2",
                "route": "catalog",
                "chapter": "04",
                "caption": "選択",
            },
        ],
    }
    index = {"movies": [movie], "generation": "generation"}
    monkeypatch.setattr(ui.guide_videos, "library", AsyncMock(return_value=index))
    monkeypatch.setattr(ui.guide_videos, "download", AsyncMock(return_value=object()))
    return ui, nodes, movie, queue


def test_guide_video_focus_caption_and_cleanup(screen: Screen) -> None:
    """手順の時刻と速度・字幕を同期し、キーボードで操作して閉じると一時URLと字幕を破棄する。"""
    ui, nodes, _, queue = screen
    player, video = ui.player, nodes["media"]
    trigger = Mock(isConnected=True)
    player.open(trigger, "04", "apply-2", "")
    nodes["dialog"].showModal.assert_called_once()
    nodes["close"].focus.assert_called_once()
    while queue:
        asyncio.run(queue.pop(0))
    assert video.src == "blob:local"
    video.play.assert_not_called()
    assert video.currentTime == 2.8
    assert nodes["caption"].textContent == "選択" and nodes["steps"].selectedIndex == 1
    video.addTextTrack.assert_called_once_with("captions", "日本語", "ja")
    assert [call.args for call in ui.window.VTTCue.new.call_args_list] == [
        (0, 2.8, "検索"),
        (2.8, 7.5, "選択"),
    ]
    player.seek(Mock(target=Mock(selectedIndex=0)))
    assert video.currentTime == 0 and nodes["caption"].textContent == "検索"
    ui.speed(Mock(target=Mock(value="1.25")))
    assert video.playbackRate == 1.25
    event = Mock(currentTarget=video, repeat=False)
    for key, expected in (("ArrowLeft", 0), ("ArrowRight", 5), ("Enter", 5)):
        event.key = key
        ui.keyboard(event)
        assert video.currentTime == expected
    event.key = " "
    video.paused = True
    ui.keyboard(event)
    event.repeat = True
    ui.keyboard(event)
    video.play.assert_called_once()
    event.repeat = False
    video.paused = False
    ui.keyboard(event)
    video.pause.assert_called_once()
    video.textTracks.length = 1
    player.close(event)
    trigger.focus.assert_called_once()
    video.removeAttribute.assert_called_once_with("src")
    video.addTextTrack.return_value.removeCue.assert_called_once_with("cue")
    ui.window.URL.revokeObjectURL.assert_called_once_with("blob:local")
    assert not player.options and not player.source and not player.generation
    player.position()
    player.close()
    nodes["dialog"].close.assert_called_once()


def test_guide_video_discard_delayed_or_failed_requests(screen: Screen) -> None:
    """再取得・閉じる操作後の遅い応答を無視し、現行の通信や再生の失敗だけを案内する。"""
    ui, nodes, movie, queue = screen
    player = ui.player
    trigger = Mock(isConnected=True)
    player.open(trigger, "04", "apply-1", "")
    player.close()
    asyncio.run(queue.pop(0))
    trigger.focus.assert_not_called()
    ui.guide_videos.download.assert_not_called()
    asyncio.run(player.find(player.serial, "09", "", ""))
    assert "視聴できる動画はありません" in nodes["message"].textContent
    ui.guide_videos.library.side_effect = ValueError("failed")
    asyncio.run(player.find(player.serial - 1, "04", "", ""))
    assert "視聴できる動画はありません" in nodes["message"].textContent
    asyncio.run(player.find(player.serial, "04", "", ""))
    assert "画面例" in nodes["message"].textContent

    async def interrupted(_: dict[str, Any], generation: str, progress: Callable[[int], bool]) -> object:
        assert progress(0)
        player.clear()
        assert not progress(1)
        return object()

    download = ui.guide_videos.download
    download.side_effect = interrupted
    asyncio.run(player.load(player.serial, movie, 0))
    ui.window.URL.createObjectURL.assert_not_called()
    download.side_effect = OSError("通信失敗")
    nodes["fallback"].hidden = True
    asyncio.run(player.load(player.serial - 1, movie, 0))
    assert nodes["fallback"].hidden
    asyncio.run(player.load(player.serial, movie, 0))
    assert not nodes["fallback"].hidden
    download.side_effect = None
    nodes["fallback"].hidden = True
    ui.client.store.getItem.side_effect = ["signed-in", "changed"]
    asyncio.run(player.load(player.serial, movie, 0))
    assert not ui.window.URL.createObjectURL.called, "[guide-session] 前の利用者の映像を渡しています"
    assert not nodes["fallback"].hidden
    ui.client.store.getItem.side_effect = None
    nodes["media"].textTracks.length = 1
    nodes["titles"].selectedIndex = 0
    player.options = [(movie, 0)]
    asyncio.run(player.load(player.serial, movie, 0))
    player.error(Mock(target=Mock(error=None)))
    assert player.source and not nodes["body"].hidden
    player.error(Mock(target=Mock(error=True)))
    assert not player.source and nodes["body"].hidden and not nodes["fallback"].hidden
