"""隔離したAWSサービスで操作動画の発行と分割取得を検証する。"""

import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from app.integrations.guide_videos import current, read

from tests.support.video.publish import activate, save
from tests.support.video.release import ASSET, prepare


def test_guide_video_storage(aws, resources, monkeypatch, tmp_path):
    """専用バケットを画面配信元と分け、発行した版の範囲取得とZIPへの読み戻しを確認する。"""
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
    data = {"commit": revision, "run": run, "full": True, "schema": 2, "files": {"04.mp4": {}}}
    index = json.dumps(data).encode()
    prefix = f"guide/{revision}/{run}/"
    save(s3, bucket, prefix + "index.json", index)
    save(s3, bucket, prefix + "04.mp4", b"one-two-three")
    digest = sha256(index).hexdigest()
    assert not activate(s3, bucket, revision, (10, 1), run, digest, lambda: False)
    assert activate(s3, bucket, revision, (10, 2), run, digest, lambda: True)
    assert not activate(s3, bucket, revision, (10, 1), run, digest, lambda: True)
    assert current(revision, run) == (bucket, data)
    assert read(bucket, prefix + "04.mp4", 4, 3) == b"two"
    prepare(s3, bucket, revision, run, digest, tmp_path / ASSET)
    with ZipFile(tmp_path / ASSET) as archive:
        assert archive.namelist() == ["index.json", "04.mp4"]
        assert archive.read("index.json") == index and archive.read("04.mp4") == b"one-two-three"
