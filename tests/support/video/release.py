"""配備・再生済みの操作動画だけをZIPにまとめ、マージ版の通常リリースを公開して匿名で検証する。"""

import json
import os
import re
import shutil
import subprocess
import sys
import traceback
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import httpx

from tests.support.video.index import digest
from tests.support.video.publish import CORRUPT, REFUSED, confirmed
from tests.support.video.verify import verify_bundle

ASSET = "tsugite-guide-videos.zip"
FILE = re.compile(r"[a-z0-9-]+\.(?:mp4|(?:ja|chapters)\.vtt)")
LIMIT = 2**31


def prepare(client, bucket: str, commit: str, run: str, expected: str, archive: Path) -> None:
    """再生確認で読み戻した索引を照合し、その実行の配布用ファイルだけを一定の順序で格納する。"""
    if not re.fullmatch("[a-f0-9]{40}", commit) or not re.fullmatch("[a-f0-9]{32}", run):
        raise ValueError(REFUSED)
    prefix = f"guide/{commit}/{run}/"
    with client.get_object(Bucket=bucket, Key=prefix + "index.json")["Body"] as body:
        raw = body.read()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(CORRUPT)
    data = json.loads(raw)
    if data["commit"] != commit or data["run"] != run or data["full"] is not True:
        raise ValueError(REFUSED)
    with ZipFile(archive, "x") as output:
        output.writestr(ZipInfo("index.json"), raw)
        for name in sorted(data["files"]):
            if not FILE.fullmatch(name):
                raise ValueError(CORRUPT)
            with client.get_object(Bucket=bucket, Key=prefix + name)["Body"] as body:
                with output.open(ZipInfo(name), "w") as target:
                    shutil.copyfileobj(body, target)


def verify_zip(archive: Path, commit: str, expected: str | None = None) -> None:
    """配布するZIP自体から新規ファイルだけを復元し、全編の実尺・字幕・ファイル一覧を照合する。"""
    if archive.stat().st_size >= LIMIT:
        raise ValueError(CORRUPT)
    with TemporaryDirectory() as temp, ZipFile(archive) as bundle:
        folder = Path(temp)
        entries = bundle.infolist()
        if len(entries) != len(set(bundle.namelist())) or sum(e.file_size for e in entries) >= LIMIT:
            raise ValueError(CORRUPT)
        for entry in entries:
            name = entry.filename
            if entry.compress_type != ZIP_STORED or (name != "index.json" and not FILE.fullmatch(name)):
                raise ValueError(CORRUPT)
            with bundle.open(entry) as source, (folder / name).open("xb") as target:
                shutil.copyfileobj(source, target)
        if expected is not None and digest(folder / "index.json") != expected:
            raise ValueError(CORRUPT)
        verify_bundle(folder, commit)


def check_asset(asset: dict, checksum: str) -> None:
    if (
        asset["name"] != ASSET
        or asset["state"] != "uploaded"
        or asset["digest"] != "sha256:" + checksum
        or not 0 < asset["size"] < LIMIT
    ):
        raise ValueError(CORRUPT)


def read_public(url: str, checksum: str, commit: str) -> None:
    """ログイン情報を送らずに読者と同じURLから取得し、公開直後の反映待ちだけを再試行する。"""
    with TemporaryDirectory() as temp:
        path = Path(temp) / ASSET
        for delay in (1, 2, 4, 8, 16, 0):
            with httpx.stream("GET", url, follow_redirects=True, timeout=120) as response:
                if response.status_code == 404 and delay:
                    sleep(delay)
                    continue
                response.raise_for_status()
                with path.open("xb") as output:
                    for block in response.iter_bytes():
                        if output.tell() + len(block) >= LIMIT:
                            raise ValueError(CORRUPT)
                        output.write(block)
                break
        if digest(path) != checksum:
            raise ValueError(CORRUPT)
        verify_zip(path, commit)


def publish(api: httpx.Client, repo: str, commit: str, deployment: int, archive: Path) -> str:
    """コミットごとに一度だけ公開する。添付のない下書きは再開し、公開済みの版は上書きしない。"""
    if not confirmed(commit, deployment):
        raise ValueError(REFUSED)
    tag = "guide-videos-" + commit
    title = f"継手API 操作動画（{commit[:9]}）"
    link = f"https://github.com/{repo}/releases/download/{tag}/{ASSET}"
    versions = api.get("releases", params={"per_page": 100}).raise_for_status().json()
    matches = [version for version in versions if version["tag_name"] == tag]
    ref = api.get(f"git/ref/tags/{tag}")
    if ref.status_code != 404:
        target = ref.raise_for_status().json()["object"]
        if target["type"] != "commit" or target["sha"] != commit or not matches:
            raise ValueError(REFUSED)
    checksum = digest(archive)
    if matches:
        (release,) = matches
        if (
            release["name"] != title
            or release["target_commitish"] != commit
            or release["author"]["login"] != "github-actions[bot]"
            or release["prerelease"]
        ):
            raise ValueError(REFUSED)
        if not release["draft"]:
            # 再撮影では実行IDが変わる。同じコミットの最初の公開版を独立して再検査する。
            (asset,) = release["assets"]
            checksum = asset["digest"].removeprefix("sha256:")
            if ref.status_code != 200 or not re.fullmatch("[a-f0-9]{64}", checksum):
                raise ValueError(REFUSED)
    else:
        notes = (
            f"[操作動画一式をダウンロード]({link})\n\n"
            "ZIPを展開し、通して見る場合は `all.mp4`、業務別に見る場合は `01.mp4` ～ `20.mp4` "
            "を開きます。役割別の通し版、日本語字幕（`.ja.vtt`）、チャプター（`.chapters.vtt`）、"
            "手順・要件別の索引（`index.json`）も収録しています。\n\n"
            "撮影には隔離環境の架空データを使用しています。\n\n"
            f"配備コミット `{commit}`\n\nZIPの SHA-256 `{checksum}`"
        )
        release = (
            api.post(
                "releases",
                json={
                    "tag_name": tag,
                    "target_commitish": commit,
                    "name": title,
                    "body": notes,
                    "draft": True,
                    "prerelease": False,
                },
            )
            .raise_for_status()
            .json()
        )
    if f"`{checksum}`" not in release["body"]:
        raise ValueError(CORRUPT)
    if release["draft"]:
        endpoint = f"releases/{int(release['id'])}"
        if not release["assets"]:
            with archive.open("rb") as contents:
                asset = (
                    api.post(
                        f"https://uploads.github.com/repos/{repo}/{endpoint}/assets",
                        params={"name": ASSET},
                        headers={"Content-Type": "application/zip"},
                        content=contents,
                    )
                    .raise_for_status()
                    .json()
                )
        else:
            (asset,) = release["assets"]
        check_asset(asset, checksum)
        if not confirmed(commit, deployment):
            raise ValueError(REFUSED)
        release = (
            api.patch(endpoint, json={"draft": False, "prerelease": False, "make_latest": "true"})
            .raise_for_status()
            .json()
        )
    (asset,) = release["assets"]
    check_asset(asset, checksum)
    if release["draft"] or release["prerelease"] or release["tag_name"] != tag:
        raise ValueError(REFUSED)
    read_public(link, checksum, commit)
    target = api.get(f"git/ref/tags/{tag}").raise_for_status().json()["object"]
    if target["type"] != "commit" or target["sha"] != commit:
        raise ValueError(REFUSED)
    return f"[操作動画のZIP]({link}) を匿名で取得し、全ファイルを照合しました。SHA-256 `{checksum}`"


def main() -> None:
    commit = os.environ["GITHUB_SHA"]
    if (
        os.environ["GITHUB_EVENT_NAME"] != "workflow_run"
        or os.environ["GITHUB_REF"] != "refs/heads/main"
        or not re.fullmatch("[a-f0-9]{40}", commit)
        or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != commit
        or json.loads(Path("deploy/rollback.json").read_bytes())
    ):
        raise ValueError(REFUSED)
    archive = Path(os.environ["RUNNER_TEMP"]) / ASSET
    expected = os.environ["GUIDE_INDEX_SHA256"]
    if sys.argv[1:] == ["prepare"]:
        import boto3

        prepare(
            boto3.client("s3"),
            os.environ["GUIDE_BUCKET"],
            commit,
            os.environ["GUIDE_RECORDING"],
            expected,
            archive,
        )
        verify_zip(archive, commit, expected)
    elif sys.argv[1:] == ["publish"]:
        repo = os.environ["GITHUB_REPOSITORY"]
        verify_zip(archive, commit, expected)
        with httpx.Client(
            base_url=f"https://api.github.com/repos/{repo}/",
            headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]},
            timeout=300,
        ) as api:
            result = publish(api, repo, commit, int(os.environ["GUIDE_DEPLOY_RUN"]), archive)
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
            print(result, file=summary)
    else:
        raise ValueError(REFUSED)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        step = next(
            frame
            for frame in reversed(traceback.extract_tb(error.__traceback__))
            if frame.filename == __file__
        )
        status = (
            f" HTTP {error.response.status_code}" if isinstance(error, httpx.HTTPStatusError) else ""
        )
        raise SystemExit(
            f"操作動画のリリースに失敗しました（{step.name}の{step.lineno}行、{type(error).__name__}{status}）。"
        ) from None
