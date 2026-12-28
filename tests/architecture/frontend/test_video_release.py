"""操作動画の試写範囲、役割ごとの編集順と配備済みの版への切り替えを検証する。"""

import base64
import json
from hashlib import sha256
from io import BytesIO

import pytest
from botocore.exceptions import ClientError

from tests.support.screen_baseline import route_sources
from tests.support.video import publish
from tests.support.video.index import editions, timeline
from tests.support.video.plan import program
from tests.support.video.preview import ALL, affected

REVISION = "c" * 40
RUN = "e" * 32
DIGEST = "4" * 64
POINTER = f"guide/{REVISION}/current.json"


def test_guide_preview_selection():
    """PRの画面と撮影元の差分を業務に結び、引き継ぎと共有部・不明な変更を漏らさない。"""
    pages = route_sources()
    assert affected({pages["members"]}) == {17}
    assert affected({pages["keys"], pages["members"]}) == {6, 15, 17}
    assert affected({pages["apply/"]}) == {4, 5, 7, 9}, "[guide-handoff]"
    assert affected({"tests/e2e/browser/test_request_workflow_link.py"}) == {4, 7, 9}
    assert affected({"README.md", "docs/generated/screens.md"}) == set()
    for files in (set(), {pages["home"]}, {pages["guide/"]}, {"deleted.py", pages["members"]}):
        assert affected(files) == ALL and len(ALL) == 20


def test_guide_edition_roles_and_offsets():
    """提供者専用の短編と通し版は管理者の操作を含まず、取り除いた時間だけ後続手順が早く始まる。"""
    shots = program()
    cuts = timeline(shots, {s.key: 4000 for s in shots})
    versions = editions(cuts, True)
    assert len(versions) == 28
    assert versions["all"].info["roles"] == ["admin", "auditor", "consumer", "leader", "provider"]
    for original, filtered in (("12", "12-provider"), ("provider", "provider-only")):
        full = versions[original]
        limited = versions[filtered]
        assert limited.info["edition"] == original
        assert limited.info["roles"] == ["provider"]
        assert full.info["roles"] == ["admin", "provider"]
        removed = {c["id"] for c in cuts["12"] if c["actor"] == "admin"}
        assert len(removed) == 3 and set(full.keys) - set(limited.keys) == removed
        assert limited.info["steps"]["published"] == full.info["steps"]["published"] - 12000
        assert limited.info["duration_ms"] == full.info["duration_ms"] - 12000
        assert list(limited.info["steps"].values()) == [start for start, _, _ in limited.captions]
    assert (
        versions["provider-only"].info["starts"]["13"]
        == versions["provider"].info["starts"]["13"] - 12000
    )
    assert set(editions({"12": cuts["12"]}, False)) == {"12", "12-provider"}


def test_guide_requires_matching_deployment(monkeypatch):
    """別の版や失敗した配備・配備後試験、別の実行の合格を発行の根拠にしない。"""
    repo = "example/portal"
    monkeypatch.setenv("GITHUB_REPOSITORY", repo)
    run = {
        "id": 21,
        "conclusion": "success",
        "head_sha": REVISION,
        "head_branch": "main",
        "path": ".github/workflows/deploy.yml",
        "event": "push",
        "repository": {"full_name": repo},
    }
    jobs = [
        {"name": name, "conclusion": "success", "run_id": 21, "head_sha": REVISION}
        for name in ("Confirm merged pull request", "deploy", "deployed-e2e")
    ]
    responses = {
        "git/ref/heads/main": {"object": {"sha": REVISION}},
        "actions/runs/21": run,
        "actions/runs/21/jobs?per_page=100&filter=latest": {"jobs": jobs},
    }

    def lookup(repository, resource):
        assert repository == repo
        return responses[resource]

    monkeypatch.setattr(publish, "github", lookup)
    assert publish.confirmed(REVISION, 21, repo)
    assert not publish.confirmed("d" * 40, 21, repo)
    for target, field, value in (
        (run, "head_sha", "d" * 40),
        (run, "conclusion", "failure"),
        (run, "event", "pull_request"),
        (run, "repository", {"full_name": "example/other"}),
        (jobs[1], "conclusion", "skipped"),
        (jobs[2], "run_id", 20),
        (jobs[2], "head_sha", "d" * 40),
        (jobs[2], "conclusion", "failure"),
    ):
        old, target[field] = target[field], value
        try:
            publish.confirmed(REVISION, 21, repo)
        except ValueError:
            target[field] = old
            continue
        raise AssertionError("[guide-deployment] 同じ実行の配備後試験を照合していません")


class Storage:
    def __init__(self):
        self.files = {}

    def put_object(self, *, Key, Body, IfNoneMatch="", IfMatch="", **options):
        if (IfNoneMatch == "*" and Key in self.files) or (
            IfMatch and IfMatch != sha256(self.files[Key]).hexdigest()
        ):
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        assert IfNoneMatch == "*" or IfMatch
        assert options["CacheControl"] == "private, no-store"
        self.files[Key] = Body

    def get_object(self, *, Key, **options):
        if Key not in self.files:
            raise ClientError({"Error": {"Code": "AccessDenied"}}, "GetObject")
        return {"Body": BytesIO(self.files[Key]), "ETag": sha256(self.files[Key]).hexdigest()}

    def head_object(self, *, Key, **options):
        value = self.files[Key]
        return {
            "ChecksumSHA256": base64.b64encode(sha256(value).digest()).decode(),
            "ContentLength": len(value),
        }


def test_guide_activation_order():
    """再実行・並行発行・切り戻しが重なっても古い実行が最新の参照を置換しない。"""
    storage = Storage()

    def release(execution, run=RUN, ready=lambda: True, commit=REVISION):
        return publish.activate(storage, "movies", commit, execution, run, DIGEST, ready)

    assert release((20, 1))
    assert not release((20, 1))
    assert not release((19, 5)), "[guide-order]"
    assert release((20, 2), run="a" * 32)
    assert not release((21, 1), ready=lambda: False)
    assert json.loads(storage.files[POINTER])["run"] == "a" * 32
    with pytest.raises(ClientError, match="PreconditionFailed"):
        release((21, 1), ready=lambda: release((22, 1), "b" * 32))
    assert json.loads(storage.files[POINTER])["run"] == "b" * 32
    # 切り戻した画面は過去のキーで公開中の動画と混ざらない。
    assert release((23, 1), commit="d" * 40)
    assert json.loads(storage.files[POINTER])["run"] == "b" * 32
    storage.files[POINTER] = b'{"execution":[]}'
    with pytest.raises((KeyError, ValueError)):
        release((24, 1))
    assert storage.files[POINTER] == b'{"execution":[]}'


def test_guide_upload_before_activation(tmp_path, monkeypatch):
    """欠落・改ざん・保存後の破損・発行直前の配備変更時に最新参照を作らない。"""
    media = tmp_path / "04.mp4"
    checksum = sha256(b"safe").hexdigest()
    data = {"run": RUN, "files": {media.name: {"sha256": checksum}}}
    monkeypatch.setattr(publish, "verify_bundle", lambda folder, commit: data)
    storage = Storage()

    def save(ready=lambda: True):
        return publish.publish(storage, "movies", tmp_path, REVISION, (10, 1), ready)

    with pytest.raises(FileNotFoundError):
        save()
    media.write_bytes(b"broken")
    with pytest.raises(ValueError, match="照合"):
        save()
    assert not storage.files
    media.write_bytes(b"safe")
    with monkeypatch.context() as patch:
        patch.setattr(storage, "head_object", lambda **kw: {"ContentLength": 4, "ChecksumSHA256": ""})
        with pytest.raises(ValueError, match="照合"):
            save()
    assert POINTER not in storage.files
    storage = Storage()
    assert not save(iter((True, False)).__next__)
    assert POINTER not in storage.files
    storage = Storage()
    assert save()
    raw = storage.files[f"guide/{REVISION}/{RUN}/index.json"]
    assert json.loads(raw) == data
    assert sha256(raw).hexdigest() == json.loads(storage.files[POINTER])["index_sha256"]
    with pytest.raises(ClientError, match="PreconditionFailed"):
        save()
    (tmp_path / "index.json").write_bytes(raw)
    for name in ("09.mp4", "17.mp4"):
        (tmp_path / name).write_bytes(b"safe")
        storage.files[f"guide/{REVISION}/{RUN}/{name}"] = b"safe"
    replay = tmp_path / "replay"
    publish.readback(storage, "movies", tmp_path, REVISION, replay)
    assert (replay / "current.json").read_bytes() == storage.files[POINTER]
    for name in ("index.json", "04.mp4", "09.mp4", "17.mp4"):
        assert (replay / name).read_bytes() == (tmp_path / name).read_bytes()
    storage.files[f"guide/{REVISION}/{RUN}/17.mp4"] = b"other"
    with pytest.raises(ValueError, match="照合"):
        publish.readback(storage, "movies", tmp_path, REVISION, tmp_path / "broken")
    storage.files[POINTER] = json.dumps(
        {**json.loads(storage.files[POINTER]), "commit": "d" * 40}
    ).encode()
    with pytest.raises(ValueError, match="発行順序"):
        publish.readback(storage, "movies", tmp_path, REVISION, tmp_path / "old")


def test_guide_publication_workflow():
    """試写をPR合否に含め、既存の配備と定期実行の完了後にのみ別ジョブで全編を生成・検査する。"""
    from pathlib import Path

    import yaml

    workflows = Path(".github/workflows")
    check = yaml.safe_load((workflows / "check.yml").read_bytes())["jobs"]
    assert "guide-preview" in check["test"]["needs"]
    assert 'test "$GUIDE_RESULT" = success' in str(check["test"]["steps"])
    preview = check["guide-preview"]
    assert "pull_request.base.sha" in str(preview) and "pull_request.head.sha" in str(preview)
    assert "environment" not in preview and "secrets." not in str(preview)
    action = yaml.safe_load(Path(".github/actions/guide-videos/action.yml").read_bytes())
    release = yaml.safe_load((workflows / "guide-videos.yml").read_bytes())
    assert "upload-artifact" not in str([preview, action, release])
    trigger = release[True]["workflow_run"]
    assert trigger == {
        "workflows": ["Deploy to AWS", "Main quality"],
        "types": ["completed"],
        "branches": ["main"],
    }
    job = release["jobs"]["publish"]
    assert job["environment"] == "main" and "head_sha == github.sha" in job["if"]
    assert "head_repository.full_name == github.repository" in job["if"]
    assert "event == 'schedule'" in job["if"] and "event == 'push'" in job["if"]
    steps = job["steps"]
    assert all("secrets." not in str(step) for step in steps)
    process = [str(step) for step in steps]
    order = [
        next(i for i, step in enumerate(process) if word in step)
        for word in (
            "./.github/actions/guide-videos",
            "deploy/rollback.json",
            "test_guide_video_playback.py",
            "configure-aws-credentials",
            "tests.support.video.publish",
            "TSUGITE_GUIDE_PLAYBACK=build/guide-videos/replay",
        )
    ]
    assert order == sorted(order)
    assert "env -i" in process[order[-1]]
    assert "base" not in steps[order[0]]["with"]
    assert "packages" not in preview.get("permissions", {})
    assert all("packages" not in j["permissions"] for j in release["jobs"].values())
    assert "tests.support.video.registry" not in str([preview, action, release])
    package = release["jobs"]["package"]
    assert package["needs"] == "publish" and "published == 'true'" in package["if"]
    assert "needs.publish.result == 'success'" in package["if"] and "refs/heads/main" in package["if"]
    assert package["permissions"] == {"contents": "read"} and package["environment"] == "guide-packages"
    assert job["outputs"]["request"] == "${{ steps.release.outputs.request }}"
    dispatch = package["steps"][-1]
    assert dispatch["run"] == "bash packages/tools/ci/request_guide_package.sh"
    assert dispatch["env"] == {
        "GUIDE_PACKAGE_DISPATCH_KEY": "${{ secrets.GUIDE_PACKAGE_DISPATCH_KEY }}",
        "REQUEST": "${{ needs.publish.outputs.request }}",
        "SOURCE": "${{ github.event.workflow_run.event }}",
    }
    receiver = yaml.safe_load(Path("deploy/aws/guide-package.yml").read_bytes())
    assert receiver[True] == {"push": {"branches": ["main"], "paths": ["request.json"]}}
    assert "upload-artifact" not in str(receiver) and "secrets." not in str(receiver)
    assert receiver["name"] == "Archive guide videos"
    store = receiver["jobs"]["store"]
    assert "github.event.repository.private == true" in store["if"]
    assert "github.repository == 'tsuji-tomonori/tsugite-api-videos'" in store["if"]
    assert store["permissions"] == {"contents": "read", "packages": "write", "id-token": "write"}
    steps = store["steps"]
    process = list(map(str, steps))
    install = next(i for i, step in enumerate(process) if "oras.tar.gz" in step)
    assert "sha256sum --check" in process[install]
    role = next(i for i, step in enumerate(process) if "configure-aws-credentials" in step)
    assert "s3:GetObject" in process[role] and "s3:PutObject" not in process[role]
    assert steps[role]["if"] == "steps.request.outputs.mode == 'archive'"
    download = next(
        i for i, step in enumerate(process) if "tests.support.video.registry download" in step
    )
    assert install < role < download and steps[download]["if"] == steps[role]["if"]
    assert "github.token" not in process[download]
    for command in ("archive", "expire"):
        (i,) = (i for i, step in enumerate(process) if f"tests.support.video.registry {command}" in step)
        assert i > download
        assert steps[i]["if"] == f"steps.request.outputs.mode == '{command}'"
        assert steps[i]["env"]["GH_TOKEN"] == "${{ github.token }}"
    receipt = receiver["jobs"]["receipt"]
    assert receipt["needs"] == "store" and receipt["permissions"] == {"contents": "write"}
    assert "needs.store.result" in str(receipt) and "refs/tags/$RESULT-$GITHUB_SHA" in str(receipt)
    player = release["jobs"]["playback"]
    assert player["needs"] == "publish" and "published == 'true'" in player["if"]
    assert "!cancelled()" in player["if"]
    assert player["environment"] == "cloudfront-e2e" and player["permissions"] == {"contents": "read"}
    assert "test_deployed_guide_video" in str(player)
