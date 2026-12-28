"""同じ版の配備と配備後試験を確認し、検査済み全編の参照を条件付きで更新する。"""

import base64
import json
import os
import re
import shutil
import subprocess
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from time import monotonic

import httpx
from botocore.exceptions import ClientError

from tests.e2e.deployed.account import portal_origin
from tests.support.video.verify import verify_bundle

REFUSED = "動画の版・配備結果・発行順序を確認できません"
CORRUPT = "保存した動画の照合に失敗しました"


def github(repository: str, resource: str) -> dict:
    """別リポジトリから配備を照合するときは、公開情報だけを認証情報なしで取得する。"""
    headers = {}
    if repository == os.environ["GITHUB_REPOSITORY"]:
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    url = f"https://api.github.com/repos/{repository}/{resource}"
    return httpx.get(url, headers=headers, timeout=30).raise_for_status().json()


def confirmed(commit: str, deployment: int, repository: str) -> bool:
    """同じ主ブランチ、配備実行、コミットに属する成功だけを使う。"""
    if github(repository, "git/ref/heads/main")["object"]["sha"] != commit:
        return False
    run = github(repository, f"actions/runs/{deployment}")
    if (
        run["id"] != deployment
        or run["conclusion"] != "success"
        or run["head_sha"] != commit
        or run["head_branch"] != "main"
        or run["path"] != ".github/workflows/deploy.yml"
        or run["event"] != "push"
        or run["repository"]["full_name"] != repository
    ):
        raise ValueError(REFUSED)
    jobs = github(repository, f"actions/runs/{deployment}/jobs?per_page=100&filter=latest")["jobs"]
    passed = {
        job["name"]
        for job in jobs
        if job["conclusion"] == "success" and job["head_sha"] == commit and job["run_id"] == deployment
    }
    if not {"Confirm merged pull request", "deploy", "deployed-e2e"} <= passed:
        raise ValueError(REFUSED)
    return True


def check_frontend(portal: str, commit: str, replay: Path | None = None) -> None:
    """配備版の入口・アプリ・操作画面と撮影に使用した静的ファイルのバイト列を比較する。"""
    static = Path("packages/frontend/dist")
    if json.loads((static / "entry.json").read_bytes()).get("guide_revision") != commit:
        raise ValueError(REFUSED)
    if replay:
        shutil.copytree(static, replay / "dist")
    with httpx.Client(base_url=portal_origin(portal), timeout=45) as web:
        for name in (
            "entry.json",
            "portal.zip",
            "app.py",
            "ui.css",
            "portal-session.js",
            "portal-ux.js",
            "index.html",
            "screen_projection.json",
        ):
            response = web.get("/" + name)
            if response.status_code != 200 or response.content != (static / name).read_bytes():
                raise ValueError(REFUSED)
            if replay:
                (replay / "dist" / name).write_bytes(response.content)


def readback(client, bucket: str, folder: Path, commit: str, replay: Path) -> None:
    """公開中の参照、索引と三役の映像を読み戻し、配備後の隔離試験へ引き渡す。"""
    prefix = f"guide/{commit}/"
    expected = (folder / "index.json").read_bytes()
    run = json.loads(expected)["run"]
    with client.get_object(Bucket=bucket, Key=prefix + "current.json")["Body"] as body:
        raw = body.read()
    pointer = json.loads(raw)
    if (
        pointer["commit"] != commit
        or pointer["run"] != run
        or pointer["index_sha256"] != sha256(expected).hexdigest()
    ):
        raise ValueError(REFUSED)
    replay.mkdir(mode=0o700)
    (replay / "current.json").write_bytes(raw)
    for name in ("index.json", "04.mp4", "09.mp4", "17.mp4"):
        with client.get_object(Bucket=bucket, Key=prefix + run + "/" + name)["Body"] as body:
            actual = body.read()
        if actual != (folder / name).read_bytes():
            raise ValueError(CORRUPT)
        (replay / name).write_bytes(actual)


def save(client, bucket: str, key: str, contents: bytes) -> None:
    """実行固有の領域へ新規保存し、転送時と保存後のチェックサムを照合する。"""
    checksum = base64.b64encode(sha256(contents).digest()).decode("ascii")
    client.put_object(
        Bucket=bucket,
        Key=key,
        Body=contents,
        IfNoneMatch="*",
        ChecksumSHA256=checksum,
        CacheControl="private, no-store",
    )
    receipt = client.head_object(Bucket=bucket, Key=key, ChecksumMode="ENABLED")
    if receipt["ContentLength"] != len(contents) or receipt["ChecksumSHA256"] != checksum:
        raise ValueError(CORRUPT)


def activate(
    client,
    bucket: str,
    commit: str,
    execution: tuple[int, int],
    run: str,
    digest: str,
    ready: Callable[[], bool],
) -> bool:
    """版ごとの参照を一度だけ置換する。旧版の再実行、並行更新、別の配備からの昇格を拒否する。"""
    if (
        not re.fullmatch("[0-9a-f]{40}", commit)
        or not re.fullmatch("[0-9a-f]{32}", run)
        or not re.fullmatch("[0-9a-f]{64}", digest)
        or min(execution) < 1
    ):
        raise ValueError(REFUSED)
    key = f"guide/{commit}/current.json"
    try:
        response = client.get_object(Bucket=bucket, Key=key)
    except ClientError as error:
        if error.response["Error"]["Code"] not in ("NoSuchKey", "AccessDenied"):
            raise
        # 一覧権限のない発行者には、未作成のオブジェクトも403になる。既存なら新規作成は失敗する。
        conditions = {"IfNoneMatch": "*"}
    else:
        prior = json.loads(response["Body"].read())
        order = prior["execution"]
        if (
            prior["commit"] != commit
            or not isinstance(order, list)
            or len(order) != 2
            or any(type(n) is not int or n < 1 for n in order)
            or not re.fullmatch("[0-9a-f]{32}", prior["run"])
            or not re.fullmatch("[0-9a-f]{64}", prior["index_sha256"])
        ):
            raise ValueError(REFUSED)
        if tuple(order) >= execution:
            return False
        conditions = {"IfMatch": response["ETag"]}
    if not ready():
        return False
    pointer = {"commit": commit, "run": run, "execution": execution, "index_sha256": digest}
    client.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(pointer).encode(),
        CacheControl="private, no-store",
        **conditions,
    )
    return True


def publish(
    client, bucket: str, folder: Path, commit: str, execution: tuple[int, int], ready: Callable[[], bool]
) -> bool:
    """全ファイルと索引をこの実行に固定して保存し、最終照合が済んでから参照を切り替える。"""
    if not ready():
        return False
    data = verify_bundle(folder, commit)
    run = data["run"]
    for filename, info in data["files"].items():
        contents = (folder / filename).read_bytes()
        if sha256(contents).hexdigest() != info["sha256"]:
            raise ValueError(CORRUPT)
        save(client, bucket, f"guide/{commit}/{run}/{filename}", contents)
    # 検査を終えた索引をそのまま直列化し、検査後に置き換えられたファイルを発行しない。
    index = (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    save(client, bucket, f"guide/{commit}/{run}/index.json", index)
    return activate(client, bucket, commit, execution, run, sha256(index).hexdigest(), ready)


def package_request(
    outputs: dict[str, str], execution: tuple[int, int], deployment: int, replay: Path
) -> dict:
    """依頼に映像や取得用URLを含めず、定期整理では保存先の情報も渡さない。"""
    request = {"commit": outputs["ScopeCompatibilitySource"], "execution": execution}
    if os.environ["GUIDE_SOURCE_EVENT"] == "schedule":
        return {**request, "mode": "expire"}
    if os.environ["GUIDE_SOURCE_EVENT"] != "push":
        raise ValueError(REFUSED)
    index = replay / "index.json"
    return {
        **request,
        "mode": "archive",
        "deployment": deployment,
        "bucket": outputs["GuideVideoBucket"],
        "role": outputs.get("GuidePackageRole", ""),
        "region": os.environ["AWS_REGION"],
        "index_sha256": sha256(index.read_bytes()).hexdigest(),
        "created": datetime.fromtimestamp(index.stat().st_mtime, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def main() -> None:
    import boto3

    started = monotonic()
    commit = os.environ["GITHUB_SHA"]
    rows = json.loads((Path(os.environ["RUNNER_TEMP"]) / "compatibility-outputs.json").read_bytes())
    outputs = {row["OutputKey"]: row["OutputValue"] for row in rows}
    deployment = int(os.environ["GUIDE_DEPLOY_RUN"])
    if (
        os.environ["GITHUB_REF"] != "refs/heads/main"
        or os.environ["GITHUB_EVENT_NAME"] != "workflow_run"
        or json.loads(Path("deploy/rollback.json").read_bytes())
        or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != commit
        or outputs["ScopeCompatibilitySource"] != commit
        or len(outputs) != len(rows)
    ):
        raise ValueError(REFUSED)

    def ready():
        if not confirmed(commit, deployment, os.environ["GITHUB_REPOSITORY"]):
            return False
        check_frontend(outputs["PortalUrl"], commit)
        return True

    folder = Path("build/guide-videos/ci")
    execution = (int(os.environ["GITHUB_RUN_ID"]), int(os.environ["GITHUB_RUN_ATTEMPT"]))
    client = boto3.client("s3")
    bucket = outputs["GuideVideoBucket"]
    published = publish(client, bucket, folder, commit, execution, ready)
    if published:
        replay = folder.with_name("replay")
        readback(client, bucket, folder, commit, replay)
        check_frontend(outputs["PortalUrl"], commit, replay)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        print(f"published={str(published).lower()}", file=output)
        if published:
            print(f"portal={portal_origin(outputs['PortalUrl'])}", file=output)
            request = package_request(outputs, execution, deployment, replay)
            print("request=" + json.dumps(request, separators=(",", ":")), file=output)
    if published:
        size = sum(path.stat().st_size for path in folder.iterdir())
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
            print(
                f"配備 {deployment}、版 {commit} の画面一致、動画・索引 {size} バイトを確認。発行処理 {monotonic() - started:.1f} 秒。",
                file=summary,
            )
    print(
        "動画を配備済みの版に切り替えました" if published else "新しい配備または生成結果を維持しました"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        step = next(
            frame
            for frame in reversed(traceback.extract_tb(error.__traceback__))
            if frame.filename == __file__
        )
        reason = type(error).__name__
        if isinstance(error, ClientError) and re.fullmatch(
            "[a-zA-Z0-9]{1,64}", code := error.response["Error"]["Code"]
        ):
            reason += "/" + code
        raise SystemExit(
            f"操作動画の発行に失敗しました（{step.name}の{step.lineno}行、{reason}）。配備と保存状態を確認してください。"
        ) from None
