"""操作動画の公開ZIPについて、配備版・同梱範囲・公開済みファイルの一致を検証する。"""

import json
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import httpx
import pytest

from tests.support.video import release, verify
from tests.support.video.index import editions, references, timeline, vtt
from tests.support.video.plan import program

REPO = "example/portal"
COMMIT = "c" * 40
RUN = "b" * 32
TAG = "guide-videos-" + COMMIT


class Storage:
    def __init__(self, files):
        self.files = files
        self.requests = []

    def get_object(self, *, Bucket, Key):
        prefix = f"guide/{COMMIT}/{RUN}/"
        assert Bucket == "movies" and Key.startswith(prefix)
        name = Key.removeprefix(prefix)
        self.requests.append(name)
        return {"Body": BytesIO(self.files[name])}


def test_guide_zip_source(tmp_path):
    """再生を確認した実行と同じ索引・配備版・全編を要求し、収録外の素材を取得しない。"""
    data = {"commit": COMMIT, "run": RUN, "full": True, "files": {"04.mp4": {}}}
    files = {"index.json": json.dumps(data).encode(), "04.mp4": b"video", "input.png": b"raw"}
    source = Storage(files)
    checksum = sha256(files["index.json"]).hexdigest()
    for duplicate in ("first", "retry"):
        release.prepare(source, "movies", COMMIT, RUN, checksum, tmp_path / duplicate)
    assert (tmp_path / "first").read_bytes() == (tmp_path / "retry").read_bytes()
    assert source.requests == ["index.json", "04.mp4"] * 2
    with ZipFile(tmp_path / "first") as bundle:
        assert bundle.namelist() == ["index.json", "04.mp4"]
        assert bundle.read("04.mp4") == b"video"
    source.requests.clear()
    try:
        release.prepare(source, "movies", COMMIT, RUN, "0" * 64, tmp_path / "other")
    except ValueError as error:
        assert str(error) == release.CORRUPT
    else:
        raise AssertionError("[guide-zip-index] 異なる索引の素材を採用しました")
    for key, value in (("commit", "a" * 40), ("run", "f" * 32), ("full", False)):
        files["index.json"] = json.dumps({**data, key: value}).encode()
        with pytest.raises(ValueError, match="発行順序"):
            release.prepare(
                source, "movies", COMMIT, RUN, sha256(files["index.json"]).hexdigest(), tmp_path / key
            )
    for n, invalid in enumerate(
        ("unedited.png", "../04.mp4", "index.json", "current.json", "debug.txt")
    ):
        files["index.json"] = json.dumps({**data, "files": {invalid: {}}}).encode()
        with pytest.raises(ValueError, match="照合"):
            release.prepare(
                source, "movies", COMMIT, RUN, sha256(files["index.json"]).hexdigest(), tmp_path / str(n)
            )
    assert set(source.requests) == {"index.json"}


def test_guide_zip_contents(tmp_path, monkeypatch):
    """全編の85ファイルを復元し、字幕改変、別版、欠落、撮影素材や外部パスの混入を拒否する。"""
    shots = program()
    cuts = timeline(shots, {s.key: 4000 for s in shots})
    videos = editions(cuts, True)
    files = {}
    for key, video in videos.items():
        files[key + ".mp4"] = key.encode()
        for suffix, cues in ((".ja.vtt", video.captions), (".chapters.vtt", video.chapters)):
            files[key + suffix] = vtt(cues, video.info["duration_ms"])
    data = {
        "schema": 2,
        "commit": COMMIT,
        "run": RUN,
        "full": True,
        "cuts": cuts,
        "requirements": references(cuts),
        "videos": {k: v.info for k, v in videos.items()},
        "files": {k: {"bytes": len(v), "sha256": sha256(v).hexdigest()} for k, v in files.items()},
        "elapsed_seconds": 42,
    }
    files["index.json"] = (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    checksum = sha256(files["index.json"]).hexdigest()
    archive = tmp_path / release.ASSET
    release.prepare(Storage(files), "movies", COMMIT, RUN, checksum, archive)
    monkeypatch.setattr(verify, "measure", lambda p, chapters: videos[p.stem].info["duration_ms"])
    release.verify_zip(archive, COMMIT, checksum)
    with ZipFile(archive) as bundle:
        assert set(bundle.namelist()) == set(files) and len(files) == 85
        assert all(bundle.read(k) == v for k, v in files.items())
    with pytest.raises(ValueError, match="照合"):
        release.verify_zip(archive, COMMIT, "f" * 64)
    damaged = tmp_path / "damaged.zip"
    for name in ("04.ja.vtt", "09.chapters.vtt", "admin.mp4"):
        with ZipFile(damaged, "w") as bundle:
            for k, v in files.items():
                bundle.writestr(k, b"changed" if k == name else v)
        try:
            release.verify_zip(damaged, COMMIT, checksum)
        except ValueError:
            pass
        else:
            raise AssertionError("[guide-zip-contents] 公開ZIPの内容の破損を見逃しました")
    with pytest.raises(ValueError, match="実尺"):
        release.verify_zip(archive, "d" * 40)
    for extra in ("stage.png", "../other.mp4", "uncut.mp4"):
        with ZipFile(damaged, "w") as bundle:
            for k, v in files.items():
                bundle.writestr(k, v)
            bundle.writestr(extra, b"not for release")
        with pytest.raises(ValueError, match="照合|実尺"):
            release.verify_zip(damaged, COMMIT)
    with ZipFile(damaged, "w") as bundle:
        for k, v in files.items():
            if k != "all.mp4":
                bundle.writestr(k, v)
    with pytest.raises(ValueError, match="実尺"):
        release.verify_zip(damaged, COMMIT)


def test_guide_zip_release(tmp_path, monkeypatch):
    """同じ配備のZIPだけを下書きから通常公開し、再送時もタグと匿名で取得した全内容を検査する。"""
    payload = b"checked zip"
    path = tmp_path / release.ASSET
    path.write_bytes(payload)
    checksum = sha256(payload).hexdigest()
    url = f"https://github.com/{REPO}/releases/download/{TAG}/{release.ASSET}"
    base = f"/repos/{REPO}/"
    actions = []
    releases = []
    target = None
    uploaded = {
        "name": release.ASSET,
        "state": "uploaded",
        "size": len(payload),
        "digest": "sha256:" + checksum,
    }
    live = True
    public = payload

    def handler(request):
        nonlocal target
        route = request.url.path.removeprefix(base)
        assert request.headers["authorization"] == "Bearer test-only"
        if request.method == "GET" and route == "releases":
            return httpx.Response(200, json=releases)
        if request.method == "GET" and route == "git/ref/tags/" + TAG:
            if not target:
                return httpx.Response(404)
            return httpx.Response(200, json={"object": {"type": "commit", "sha": target}})
        if request.method == "POST" and route == "releases":
            draft = json.loads(request.content)
            assert draft["tag_name"] == TAG and draft["target_commitish"] == COMMIT
            assert (
                draft["draft"]
                and not draft["prerelease"]
                and checksum in draft["body"]
                and url in draft["body"]
            )
            releases.append(
                {**draft, "id": 77, "assets": [], "author": {"login": "github-actions[bot]"}}
            )
            actions.append("draft")
            return httpx.Response(201, json=releases[0])
        if request.method == "POST" and route == "releases/77/assets":
            assert (
                request.url.host == "uploads.github.com" and request.url.params["name"] == release.ASSET
            )
            assert request.headers["content-type"] == "application/zip" and request.content == payload
            assert request.headers["content-length"] == str(len(payload))
            releases[0]["assets"].append(uploaded)
            actions.append("upload")
            return httpx.Response(201, json=uploaded)
        assert request.method == "PATCH" and route == "releases/77"
        assert json.loads(request.content) == {
            "draft": False,
            "prerelease": False,
            "make_latest": "true",
        }
        assert live and len(releases[0]["assets"]) == 1
        actions.append("publish")
        releases[0]["draft"] = False
        target = COMMIT
        return httpx.Response(200, json=releases[0])

    @contextmanager
    def anonymous(method, link, *, follow_redirects, timeout):
        assert method == "GET" and link == url and follow_redirects
        actions.append("anonymous")
        yield httpx.Response(200, content=public, request=httpx.Request(method, link))

    def verified(path, commit):
        assert path.read_bytes() == payload and commit == COMMIT, "[guide-zip-public]"
        actions.append("verified")

    def ready(commit, deployment):
        assert commit == COMMIT and deployment == 123
        return live

    monkeypatch.setattr(release, "confirmed", ready)
    monkeypatch.setattr(release, "verify_zip", verified)
    monkeypatch.setattr(httpx, "stream", anonymous)
    with httpx.Client(
        base_url=f"https://api.github.com{base}",
        headers={"Authorization": "Bearer test-only"},
        transport=httpx.MockTransport(handler),
    ) as api:

        def send():
            return release.publish(api, REPO, COMMIT, 123, path)

        live = False
        with pytest.raises(ValueError, match="発行順序"):
            send()
        assert not actions
        live = True
        uploaded["digest"] = "sha256:" + "0" * 64
        try:
            send()
        except ValueError as error:
            assert str(error) == release.CORRUPT
        else:
            raise AssertionError("[guide-zip-upload] 破損した添付を公開しました")
        assert actions == ["draft", "upload"], "[guide-zip-upload]"
        uploaded["digest"] = "sha256:" + checksum
        with monkeypatch.context() as patch:
            checks = iter((True, False))
            patch.setattr(release, "confirmed", lambda *_: next(checks))
            with pytest.raises(ValueError, match="発行順序"):
                send()
        assert actions == ["draft", "upload"]
        assert url in send()
        assert actions == ["draft", "upload", "publish", "anonymous", "verified"]
        actions.clear()
        path.write_bytes(b"re-rendered with another recording id")
        assert checksum in send()
        assert actions == ["anonymous", "verified"]
        target = "f" * 40
        with pytest.raises(ValueError, match="発行順序"):
            send()
        target = COMMIT
        public = b"changed"
        try:
            send()
        except ValueError as error:
            assert str(error) == release.CORRUPT
        else:
            raise AssertionError("[guide-zip-public] 匿名取得した別内容を成功にしました")
        assert actions == ["anonymous", "verified", "anonymous"]


def test_guide_zip_latest():
    """READMEから公開ZIPの最新版を直接取得でき、各版のリリース一覧へも移動できる。"""
    from packages.tools.design.entrypoints import ROOT, entrypoints

    source = entrypoints(ROOT)["README.md"]
    section = source.split("### マージ時の動画をまとめて取得する")[1]
    releases = "https://github.com/tsuji-tomonori/tsugite-api/releases"
    assert f"]({releases}/latest/download/{release.ASSET})" in section, "[guide-zip-latest]"
    assert f"]({releases})" in section
    assert source == (ROOT / "README.md").read_text()
    assert "アクセストークン" not in section
