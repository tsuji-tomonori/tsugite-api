"""操作中の画面と同じ版で、許可された手順の動画を取得する。"""

from base64 import b64decode
from collections.abc import Callable
from hashlib import sha256
from typing import Any
from urllib.parse import urlencode

from js import window

from apis import client

UNAVAILABLE = "この版の動画を開けません。ガイドの手順と画面例をご利用ください。"


async def library() -> dict[str, Any]:
    """許可された動画を取得し、画面の版との一致を確認する。"""
    if not client.guide_revision:
        raise ValueError(UNAVAILABLE)
    query = urlencode({"revision": client.guide_revision})
    data = await client.request_object(f"/guide-videos?{query}")
    if data["revision"] != client.guide_revision:
        raise ValueError(UNAVAILABLE)
    return data


async def download(movie: dict[str, Any], generation: str, progress: Callable[[int], bool]) -> Any:
    """世代が変わったら読み込みを止め、全体の照合が済んだ動画だけをブラウザーに渡す。"""
    from pyodide.ffi import to_js

    parts = window.Array.new()
    digest = sha256()
    for number in range(movie["parts"]):
        if not progress(number):
            return None
        query = urlencode(dict(revision=client.guide_revision, generation=generation, part=number))
        item = await client.request_object(f"/guide-videos/{movie['edition']}?{query}")
        if item["part"] != number:
            raise ValueError(UNAVAILABLE)
        chunk = b64decode(item["content"], validate=True)
        digest.update(chunk)
        parts.push(window.Uint8Array.new(to_js(chunk)))
    if not movie["parts"] or digest.hexdigest() != movie["sha256"]:
        raise ValueError(UNAVAILABLE)
    options = window.Object.new()
    options.type = "video/mp4"
    return window.Blob.new(parts, options)
