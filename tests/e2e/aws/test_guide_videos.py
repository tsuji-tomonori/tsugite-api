"""隔離したAWSサービスで操作動画の発行と分割取得を検証する。"""

import json
from hashlib import sha256
from pathlib import Path

import pytest
from app.integrations.guide_videos import current, read

from tests.support.video.publish import activate, save
from tests.support.video.registry import download


def test_guide_video_storage(aws, resources, monkeypatch, tmp_path):
    """合成テンプレートの専用バケットと画面配信元を分け、発行後にだけ一致する映像の範囲を読める。"""
    template = json.loads(Path("packages/infra/cdk.out/TsugiteApi.template.json").read_bytes())
    bucket = resources[template["Outputs"]["GuideVideoBucket"]["Value"]["Ref"]]
    portal = resources["Web3C8945DB"]
    assert bucket != portal
    s3 = aws.client("s3")
    assert all(s3.get_public_access_block(Bucket=bucket)["PublicAccessBlockConfiguration"].values())
    monkeypatch.setenv("GUIDE_VIDEO_BUCKET", bucket)
    monkeypatch.setenv("GUIDE_PORTAL_BUCKET", portal)
    revision, run = "a" * 40, "b" * 32
    s3.put_object(
        Bucket=portal, Key="entry.json", Body=json.dumps({"guide_revision": revision}).encode()
    )
    files = {"04.mp4": b"one-two-three", "04.ja.vtt": b"ja", "04.chapters.vtt": b"chapter"}
    data = {
        "commit": revision,
        "run": run,
        "full": True,
        "schema": 2,
        "files": {
            name: {"bytes": len(body), "sha256": sha256(body).hexdigest()}
            for name, body in files.items()
        },
    }
    index = json.dumps(data).encode()
    prefix = f"guide/{revision}/{run}/"
    save(s3, bucket, prefix + "index.json", index)
    for name, body in files.items():
        save(s3, bucket, prefix + name, body)
    digest = sha256(index).hexdigest()
    assert not activate(s3, bucket, revision, (10, 1), run, digest, lambda: False)
    assert activate(s3, bucket, revision, (10, 2), run, digest, lambda: True)
    assert not activate(s3, bucket, revision, (10, 1), run, digest, lambda: True)
    assert current(revision, run) == (bucket, data)
    assert read(bucket, prefix + "04.mp4", 4, 3) == b"two"
    request = {"bucket": bucket, "commit": revision, "index_sha256": digest, "execution": [10, 2]}
    folder = tmp_path / "archive"
    with pytest.raises(ValueError, match="発行順序"):
        download(s3, {**request, "execution": [10, 1]}, folder)
    assert not folder.exists()
    download(s3, request, folder)
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == {"index.json": index, **files}
