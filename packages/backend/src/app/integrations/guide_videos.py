"""公開画面の配備版と非公開動画の発行版を照合して、指定された範囲だけを読み出す。"""

import json
import os
import re
from functools import lru_cache
from hashlib import sha256

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException

UNAVAILABLE = "この版の動画を取得できません。ガイドの手順と画面例をお使いください"
PART_SIZE = 2 * 1024 * 1024


def read(bucket: str, key: str, start: int = 0, size: int = 0) -> bytes:
    """利用者に保管先を渡さず、分割応答をLambdaの同期応答上限内に収める。"""
    try:
        bounds = {"Range": f"bytes={start}-{start + size - 1}"} if size else {}
        #: オブジェクト保管（Amazon S3） / 配備情報・操作動画を取得
        data = boto3.client("s3").get_object(Bucket=bucket, Key=key, **bounds)
        with data["Body"] as stream:
            result = stream.read()
        if size and len(result) != size:
            raise HTTPException(503, UNAVAILABLE)
        return result
    except ClientError as exc:
        missing = exc.response["Error"]["Code"] in {"NoSuchKey", "AccessDenied"}
        raise HTTPException(404 if missing else 503, UNAVAILABLE) from exc
    except BotoCoreError as exc:
        raise HTTPException(503, UNAVAILABLE) from exc


@lru_cache(maxsize=2)
def index(bucket: str, revision: str, run: str, digest: str) -> dict:
    """同じ実行の変更しない索引だけを共有する。配備版と発行先は毎回読み直す。"""
    raw = read(bucket, f"guide/{revision}/{run}/index.json")
    if sha256(raw).hexdigest() != digest:
        raise HTTPException(503, UNAVAILABLE)
    data = json.loads(raw)
    if (
        data["schema"] != 2
        or data["full"] is not True
        or data["commit"] != revision
        or data["run"] != run
    ):
        raise HTTPException(503, UNAVAILABLE)
    return data


def current(revision: str, generation: str | None = None) -> tuple[str, dict]:
    """配備中、切り戻し中、再発行後の旧画面からは異なる動画を取得できないようにする。"""
    portal = os.getenv("GUIDE_PORTAL_BUCKET")
    bucket = os.getenv("GUIDE_VIDEO_BUCKET")
    if not portal or not bucket:
        raise HTTPException(404, UNAVAILABLE)
    try:
        entry = json.loads(read(portal, "entry.json"))
        if entry.get("guide_revision") != revision:
            raise HTTPException(404, UNAVAILABLE)
        pointer = json.loads(read(bucket, f"guide/{revision}/current.json"))
        run = pointer["run"]
        if (
            pointer["commit"] != revision
            or not re.fullmatch("[0-9a-f]{32}", run)
            or (generation is not None and generation != run)
        ):
            raise HTTPException(404, UNAVAILABLE)
        return bucket, index(bucket, revision, run, pointer["index_sha256"])
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise HTTPException(503, UNAVAILABLE) from exc
