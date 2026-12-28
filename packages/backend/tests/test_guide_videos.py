"""公開画面と非公開動画の版、役割、取得するバイト範囲をポータルの境界で検査する。"""

import base64
import json
from hashlib import sha256
from io import BytesIO

from app.integrations import guide_videos
from botocore.exceptions import ClientError, EndpointConnectionError

from tests.support.catalog import headers

REVISION = "a" * 40
RUN = "b" * 32
VERSION = {"revision": REVISION}
PART = {**VERSION, "generation": RUN, "part": 0}
PATH = "/api/guide-videos"
PREFIX = f"guide/{REVISION}/{RUN}/"


def objects():
    media = b"a" * guide_videos.PART_SIZE + b"last"
    data = {
        "schema": 2,
        "commit": REVISION,
        "run": RUN,
        "full": True,
        "videos": {},
        "cuts": {},
        "files": {},
    }
    result = {"entry.json": json.dumps({"guide_revision": REVISION}).encode()}
    for name, role in (("04", "consumer"), ("09", "provider"), ("17", "admin")):
        step = "step" + name
        data["videos"][name] = {
            "edition": name,
            "roles": [role],
            "duration_ms": 3200,
            "steps": {step: 0},
        }
        data["cuts"][name] = [{"id": step, "text": "確認" + name, "route": "home"}]
        data["files"][name + ".mp4"] = {"bytes": len(media), "sha256": sha256(media).hexdigest()}
        result[PREFIX + name + ".mp4"] = media
    index = json.dumps(data).encode()
    result[f"guide/{REVISION}/current.json"] = json.dumps(
        {
            "run": RUN,
            "commit": REVISION,
            "index_sha256": sha256(index).hexdigest(),
        }
    ).encode()
    result[PREFIX + "index.json"] = index
    return result


class Storage:
    def __init__(self):
        self.data = objects()
        self.reads = []

    def get_object(self, *, Bucket, Key, Range=""):
        assert Bucket == ("portal" if Key == "entry.json" else "private")
        self.reads.append((Key, Range))
        if Key not in self.data:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        value = self.data[Key]
        if isinstance(value, Exception):
            raise value
        if Range:
            start, stop = map(int, Range.removeprefix("bytes=").split("-"))
            value = value[start : stop + 1]
        return {"Body": BytesIO(value)}


def storage(monkeypatch):
    client = Storage()
    guide_videos.index.cache_clear()
    monkeypatch.setenv("GUIDE_PORTAL_BUCKET", "portal")
    monkeypatch.setenv("GUIDE_VIDEO_BUCKET", "private")
    monkeypatch.setattr(guide_videos.boto3, "client", lambda name: client)
    return client


def test_guide_video_roles_and_ranges(portal, monkeypatch):
    """索引と映像の直取得の両方で本人を確認し、他の役割やファイル名を公開しない。"""
    client = storage(monkeypatch)
    assert portal.get(PATH, params=VERSION).status_code == 401
    assert portal.get(PATH + "/17", params=PART).status_code == 401
    assert not client.reads
    for role, visible in (("consumer", ["04"]), ("provider", ["04", "09"]), ("admin", ["04", "17"])):
        auth = headers(portal, role)
        response = portal.get(PATH, headers=auth, params=VERSION)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        library = response.json()
        assert library["generation"] == RUN and library["revision"] == REVISION
        assert [row["edition"] for row in library["movies"]] == visible
        assert not any(word in response.text for word in (".mp4", ".json", "private", "/guide/", "http"))
        for name in ("04", "09", "17"):
            client.reads.clear()
            first = portal.get(PATH + "/" + name, headers=auth, params=PART)
            if name not in visible:
                assert first.status_code == 403, "[guide-direct] 権限外の直取得を拒否していません"
                assert not any(key.endswith(".mp4") for key, _ in client.reads)
                assert "確認" + name not in response.text
                continue
            assert first.status_code == 200
            assert first.headers["cache-control"] == "no-store"
            second = portal.get(PATH + "/" + name, headers=auth, params={**PART, "part": 1}).json()
            whole = base64.b64decode(first.json()["content"]) + base64.b64decode(second["content"])
            assert second["part"] == 1 and whole == client.data[PREFIX + name + ".mp4"]
            row = next(m for m in library["movies"] if m["edition"] == name)
            assert row["parts"] == 2 and row["sha256"] == sha256(whole).hexdigest()
            assert row["cues"][0]["caption"] == "確認" + name
    assert portal.get(PATH + "/12-provider", headers=auth, params=PART).status_code == 422


def test_guide_video_rejects_stale_or_missing_media(portal, monkeypatch):
    """別配備、切戻し、別世代、欠落、破損と取得失敗は旧版に戻さず案内だけを返す。"""
    auth = headers(portal, "consumer")
    monkeypatch.delenv("GUIDE_VIDEO_BUCKET", raising=False)
    assert portal.get(PATH, headers=auth, params=VERSION).status_code == 404
    assert portal.get(PATH, headers=auth, params={"revision": "main"}).status_code == 422
    client = storage(monkeypatch)
    for change in ({"revision": "c" * 40}, {"generation": "e" * 32}, {"part": 2}):
        assert portal.get(PATH + "/04", headers=auth, params={**PART, **change}).status_code == 404
    assert not any(name.endswith(".mp4") for name, _ in client.reads)
    for name, value, status in (
        ("entry.json", b"{}", 404),
        (f"guide/{REVISION}/current.json", None, 404),
        (f"guide/{REVISION}/current.json", b"{}", 503),
        (PREFIX + "index.json", b"{}", 503),
        (PREFIX + "04.mp4", b"short", 503),
        (PREFIX + "04.mp4", EndpointConnectionError(endpoint_url="https://example.invalid"), 503),
        (PREFIX + "04.mp4", ClientError({"Error": {"Code": "SlowDown"}}, "GetObject"), 503),
    ):
        guide_videos.index.cache_clear()
        before = client.data.pop(name)
        if value is not None:
            client.data[name] = value
        if not name.endswith(".mp4"):
            assert portal.get(PATH, headers=auth, params=VERSION).status_code == status
        response = portal.get(PATH + "/04", headers=auth, params=PART)
        assert response.status_code == status
        assert "手順と画面例" in response.text
        assert "example.invalid" not in response.text
        client.data[name] = before
