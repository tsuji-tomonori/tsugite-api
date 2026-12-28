"""操作動画の保存先、配備版と読み戻しの一致、保存期限の適用範囲を検証する。"""

import json
import shutil
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from subprocess import CompletedProcess

import httpx
import pytest

from tests.support.video import registry
from tests.support.video.verify import SUFFIXES

REPO = "example/portal-guide-videos"
COMMIT = "c" * 40
TAG = f"sha-{COMMIT}-123-2"
PACKAGE = {
    "name": "portal-guide-videos",
    "package_type": "container",
    "owner": {"login": "example"},
    "repository": {"full_name": REPO, "id": 11},
    "visibility": "private",
}
RESOURCE = "/users/example/packages/container/portal-guide-videos"


def test_guide_package_private(monkeypatch):
    """未作成時は空の印だけを登録し、公開・別の連携先・匿名取得可能・照合失敗時には動画を送らない。"""
    statuses = iter((404, 404, 200))
    package = PACKAGE.copy()
    sent = []
    source = {**package["repository"], "private": False}

    def metadata(request):
        if request.url.path == "/repos/" + REPO:
            return httpx.Response(200, json=source)
        assert request.url.path == RESOURCE and request.method == "GET"
        return httpx.Response(next(statuses, 200), json=package)

    def anonymous(url, *, params):
        assert url == "https://ghcr.io/token"
        assert params == {"service": "ghcr.io", "scope": "repository:example/portal-guide-videos:pull"}
        return httpx.Response(status)

    monkeypatch.setattr(registry, "sleep", lambda delay: None)
    monkeypatch.setattr(registry, "oras", lambda *args: sent.append(args))
    monkeypatch.setattr(httpx, "get", anonymous)
    status = 403
    with httpx.Client(base_url="https://api.github.com", transport=httpx.MockTransport(metadata)) as api:
        store = registry.Registry(api, REPO)
        for name, private in ((REPO, False), ("example/other", True)):
            source.update(full_name=name, private=private)
            try:
                store.private(create=True)
            except ValueError:
                assert not sent
                continue
            raise AssertionError("[guide-package-source] 発行元が公開または別のリポジトリです")
        source.update(full_name=REPO, private=True)
        store.private(create=True)
        assert sent == [
            (
                "push",
                "--artifact-type",
                registry.MEDIA + ".setup",
                "--annotation",
                "org.opencontainers.image.source=https://github.com/" + REPO,
                "ghcr.io/example/portal-guide-videos:format-v1",
            )
        ]
        for field, other in (
            ("visibility", "public"),
            ("visibility", "internal"),
            ("owner", {"login": "other"}),
            ("name", "other"),
            ("repository", {"full_name": "example/other"}),
            ("repository", {"full_name": REPO, "id": 12}),
        ):
            package[field] = other
            try:
                store.private(create=True)
            except ValueError:
                package[field] = PACKAGE[field]
                continue
            raise AssertionError("[guide-package-private] 非公開の連携先を確認していません")
        for status in (200, 500):
            with pytest.raises(ValueError, match="非公開"):
                store.private()
        statuses = iter((403, 500, 404))
        for create in (True, True, False):
            with pytest.raises(httpx.HTTPStatusError):
                store.private(create=create)
        assert len(sent) == 1


def test_guide_package_archive(tmp_path, monkeypatch):
    """配備の索引と全編だけを版固有のタグへ保存し、読み戻した字幕・索引・タグの取り違えを拒否する。"""
    folder = tmp_path / "ci"
    payload = b"verified"
    files = {}
    for suffix in SUFFIXES:
        name = "04" + suffix
        files[name] = {"bytes": len(payload), "sha256": sha256(payload).hexdigest()}
    data = {"commit": COMMIT, "run": "a" * 32, "files": files, "videos": {"04": {}}, "full": True}
    raw = json.dumps(data).encode()
    request = {
        "bucket": "private-guide",
        "deployment": 21,
        "commit": COMMIT,
        "execution": [123, 2],
        "index_sha256": sha256(raw).hexdigest(),
        "created": "2026-01-01T00:00:00Z",
    }
    pointer = {
        "commit": COMMIT,
        "run": data["run"],
        "execution": [123, 2],
        "index_sha256": request["index_sha256"],
    }
    reads = []

    class Storage:
        def get_object(self, *, Bucket, Key):
            assert Bucket == "private-guide"
            reads.append(Key)
            if Key == f"guide/{COMMIT}/current.json":
                return {"Body": BytesIO(json.dumps(pointer).encode())}
            assert Key.startswith(f"guide/{COMMIT}/" + data["run"] + "/")
            return {"Body": BytesIO(raw if Key.endswith("index.json") else payload)}

    client = Storage()
    for execution in ([122, 2], [123, 1]):
        try:
            registry.download(client, {**request, "execution": execution}, folder)
        except ValueError:
            assert reads.pop() == f"guide/{COMMIT}/current.json" and not reads
            continue
        raise AssertionError("[guide-package-execution] 別の実行の動画を保存しようとしました")
    with pytest.raises(ValueError, match="発行順序"):
        registry.download(client, {**request, "index_sha256": "d" * 64}, folder)
    original = raw
    raw = b"other"
    with pytest.raises(ValueError, match="照合"):
        registry.download(client, request, folder)
    raw = original
    registry.download(client, request, folder)
    assert {p.name for p in folder.iterdir()} == {"index.json", *files}
    assert all((folder / name).read_bytes() == payload for name in files)
    manifest = b"manifest"
    reference = "sha256:" + sha256(manifest).hexdigest()
    target = "ghcr.io/example/portal-guide-videos"
    events = []

    def verify(path, revision):
        assert (path, revision) == (folder, COMMIT)
        events.append("verify")
        return data

    def execute(args, *, env, input, cwd, **options):
        assert env.keys() == {"HOME", "PATH"} and input == b"example-credential"
        assert "example-credential" not in str(args)
        assert args[-3:] == ["--username", "tester", "--password-stdin"]
        events.append(args[1])
        if args[1] == "push":
            assert cwd == folder
            assert args[-8:-3] == [
                f"{target}:{TAG}",
                "index.json:application/json",
                "04.chapters.vtt:text/vtt",
                "04.ja.vtt:text/vtt",
                "04.mp4:video/mp4",
            ]
            assert "org.opencontainers.image.revision=" + COMMIT in args
            assert "org.opencontainers.image.created=" + request["created"] in args, (
                "[guide-package-created]"
            )
            Path(args[args.index("--export-manifest") + 1]).write_bytes(manifest)
        elif args[1] == "pull":
            assert args[4] == f"{target}@{reference}"
            restored = Path(args[3])
            shutil.copytree(folder, restored)
            if corrupt in ("04.ja.vtt", "index.json"):
                (restored / corrupt).write_bytes(b"replaced")
        else:
            assert args[1:3] == ["resolve", f"{target}:{TAG}"]
        return CompletedProcess(args, 0, b"other" if corrupt == "tag" else reference.encode())

    monkeypatch.setattr(registry, "verify_bundle", verify)
    monkeypatch.setattr(
        registry,
        "confirmed",
        lambda commit, run, repo: (commit, run, repo) == (COMMIT, 21, registry.APPLICATION),
    )
    monkeypatch.setattr(registry.subprocess, "run", execute)
    monkeypatch.setenv("GITHUB_ACTOR", "tester")
    monkeypatch.setenv("GH_TOKEN", "example-credential")
    monkeypatch.setenv("GITHUB_RUN_ID", "999")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "8")
    with httpx.Client() as api:
        store = registry.Registry(api, REPO)
        monkeypatch.setattr(store, "private", lambda create=False: events.append(("private", create)))
        corrupt = ""
        assert TAG in store.archive(folder, request)
        assert events == ["verify", ("private", True), "push", ("private", False), "pull", "resolve"]
        events.clear()
        with pytest.raises(ValueError, match="発行順序"):
            store.archive(folder, {**request, "deployment": 22})
        assert "push" not in events
        for corrupt in ("04.ja.vtt", "index.json", "tag"):
            try:
                store.archive(folder, request)
            except ValueError as error:
                assert "照合" in str(error) or "業務・字幕" in str(error)
                continue
            raise AssertionError("[guide-package-files] 保存後の差し替えを見逃しました")
        events.clear()
        (folder / "index.json").write_bytes(b"other")
        with pytest.raises(ValueError, match="照合"):
            store.archive(folder, request)
        assert "push" not in events


def test_guide_package_expiry(monkeypatch):
    """45日経過後も別の発行元や種類、タグ変更、初期設定用の版を削除せず、複数ページを処理する。"""
    now = datetime(2026, 12, 28, tzinfo=UTC)
    versions = {
        i: {
            "id": i,
            "created_at": (now - timedelta(days=45)).isoformat(),
            "name": f"sha256:{i:064x}",
            "metadata": {"container": {"tags": [TAG]}},
        }
        for i in range(1, 10)
    }
    versions[2]["created_at"] = (now - timedelta(days=45) + timedelta(seconds=1)).isoformat()
    versions[3]["metadata"]["container"]["tags"] = ["format-v1"]
    versions[4]["metadata"]["container"]["tags"].append("keep")
    removed = []

    def manifest(*args):
        assert args[:2] == ("manifest", "fetch")
        number = int(args[2].split("sha256:")[1], 16)
        return json.dumps(
            {
                "artifactType": registry.MEDIA if number != 5 else "other",
                "annotations": {
                    "org.opencontainers.image.source": "https://github.com/" + REPO
                    if number != 6
                    else "other",
                    "org.opencontainers.image.revision": COMMIT if number != 7 else "b" * 40,
                },
            }
        )

    def handle(request):
        path = request.url.path
        if path == "/repos/" + REPO:
            return httpx.Response(200, json={**PACKAGE["repository"], "private": True})
        if path == RESOURCE:
            return httpx.Response(200, json=PACKAGE)
        if path == RESOURCE + "/versions":
            assert not removed
            if request.url.params["page"] == "1":
                return httpx.Response(
                    200, json=list(versions.values())[:4], headers={"Link": '</next>; rel="next"'}
                )
            return httpx.Response(200, json=list(versions.values())[4:])
        number = int(path.rsplit("/", 1)[1])
        assert path == f"{RESOURCE}/versions/{number}"
        if request.method == "DELETE":
            removed.append(number)
            return httpx.Response(204)
        if number == 8:
            return httpx.Response(
                200, json={**versions[number], "metadata": {"container": {"tags": ["keep"]}}}
            )
        return httpx.Response(200, json=versions[number])

    monkeypatch.setattr(registry, "oras", manifest)
    monkeypatch.setattr(httpx, "get", lambda *args, **kwargs: httpx.Response(403))
    with httpx.Client(base_url="https://api.github.com", transport=httpx.MockTransport(handle)) as api:
        registry.Registry(api, REPO).expire(now)
    assert removed == [1, 9], "[guide-package-expiry]"
