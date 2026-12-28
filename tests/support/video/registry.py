"""配備済みの操作動画だけを非公開の GitHub Packages に保存し、対象の版を期限管理する。"""

import json
import os
import re
import shutil
import subprocess
import sys
import traceback
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

import httpx

from tests.support.video.index import digest
from tests.support.video.publish import CORRUPT, REFUSED, confirmed
from tests.support.video.verify import verify_bundle, verify_files

MEDIA = "application/vnd.tsugite.guide-videos.v1"
APPLICATION = "tsuji-tomonori/tsugite-api"
UNSAFE_DESTINATION = "操作動画のパッケージが非公開であることを確認できません"


def download(client, request: dict, folder: Path) -> None:
    """再生を確認した実行と同じ非公開の索引を検証してから、掲載されたファイルだけを取得する。"""
    commit = request["commit"]
    execution = request["execution"]
    if (
        not re.fullmatch(r"[a-f0-9]{40}", commit)
        or not isinstance(execution, list)
        or len(execution) != 2
        or any(type(n) is not int or n < 1 for n in execution)
    ):
        raise ValueError(REFUSED)
    prefix = f"guide/{commit}/"
    bucket = request["bucket"]
    with client.get_object(Bucket=bucket, Key=prefix + "current.json")["Body"] as body:
        pointer = json.load(body)
    if (
        pointer["commit"] != commit
        or pointer["execution"] != execution
        or pointer["index_sha256"] != request["index_sha256"]
        or not re.fullmatch("[a-f0-9]{32}", pointer["run"])
    ):
        raise ValueError(REFUSED)
    prefix += pointer["run"] + "/"
    with client.get_object(Bucket=bucket, Key=prefix + "index.json")["Body"] as body:
        raw = body.read()
    if sha256(raw).hexdigest() != request["index_sha256"]:
        raise ValueError(CORRUPT)
    data = json.loads(raw)
    if data["commit"] != commit or data["run"] != pointer["run"] or data["full"] is not True:
        raise ValueError(REFUSED)
    folder.mkdir(parents=True, mode=0o700)
    (folder / "index.json").write_bytes(raw)
    for name in data["files"]:
        if not re.fullmatch(r"[a-z0-9-]+\.(?:mp4|(?:ja|chapters)\.vtt)", name):
            raise ValueError(CORRUPT)
        with client.get_object(Bucket=bucket, Key=prefix + name)["Body"] as body:
            with (folder / name).open("xb") as output:
                shutil.copyfileobj(body, output)


def oras(*args: str, cwd: Path | None = None) -> bytes:
    """認証情報をコマンド行・設定ファイル・ログに残さず、指定したレジストリ操作だけを実行する。"""
    with TemporaryDirectory() as home:
        return subprocess.run(
            ["oras", *args, "--username", os.environ["GITHUB_ACTOR"], "--password-stdin"],
            cwd=cwd,
            env={"HOME": home, "PATH": os.environ["PATH"]},
            input=os.environ["GH_TOKEN"].encode(),
            capture_output=True,
            check=True,
            timeout=600,
        ).stdout


class Registry:
    def __init__(self, api: httpx.Client, repository: str):
        self.api = api
        self.repository = repository
        owner, project = repository.lower().split("/")
        self.name = project
        self.path = f"{owner}/{self.name}"
        self.resource = f"/users/{owner}/packages/container/{self.name}"
        self.source = f"https://github.com/{repository}"

    def private(self, *, create: bool = False) -> None:
        """非公開の発行元でだけ初期化し、保存先の設定・連携先・匿名取得の拒否を確認する。"""
        source = self.api.get(f"/repos/{self.repository}").raise_for_status().json()
        if source["private"] is not True or source["full_name"] != self.repository:
            raise ValueError(UNSAFE_DESTINATION)
        response = self.api.get(self.resource)
        if create and response.status_code == 404:
            oras(
                "push",
                "--artifact-type",
                MEDIA + ".setup",
                "--annotation",
                "org.opencontainers.image.source=" + self.source,
                f"ghcr.io/{self.path}:format-v1",
            )
            for delay in (1, 2, 4, 8, 16):
                sleep(delay)
                response = self.api.get(self.resource)
                if response.status_code != 404:
                    break
        package = response.raise_for_status().json()
        if (
            package["visibility"] != "private"
            or package["package_type"] != "container"
            or package["name"] != self.name
            or package["owner"]["login"].lower() != self.path.split("/")[0]
            or package["repository"]["full_name"] != self.repository
            or package["repository"]["id"] != source["id"]
        ):
            raise ValueError(UNSAFE_DESTINATION)
        anonymous = httpx.get(
            "https://ghcr.io/token",
            params={"service": "ghcr.io", "scope": f"repository:{self.path}:pull"},
        )
        if anonymous.status_code not in (401, 403):
            raise ValueError(UNSAFE_DESTINATION)

    def archive(self, folder: Path, request: dict) -> str:
        """発行時に読み戻した索引と全編を検証し、保存した全ファイルとタグの参照先を照合する。"""
        commit = request["commit"]
        index = (folder / "index.json").read_bytes()
        data = verify_bundle(folder, commit)
        if sha256(index).hexdigest() != request["index_sha256"]:
            raise ValueError(CORRUPT)
        run, attempt = request["execution"]
        tag = f"sha-{commit}-{run}-{attempt}"
        target = f"ghcr.io/{self.path}"
        layers = [
            name + (":video/mp4" if name.endswith(".mp4") else ":text/vtt")
            for name in sorted(data["files"])
        ]
        self.private(create=True)
        if not confirmed(commit, request["deployment"], APPLICATION):
            raise ValueError(REFUSED)
        with TemporaryDirectory() as temp:
            manifest = Path(temp) / "manifest.json"
            restored = Path(temp) / "restored"
            oras(
                "push",
                "--artifact-type",
                MEDIA,
                "--annotation",
                "org.opencontainers.image.source=" + self.source,
                "--annotation",
                "org.opencontainers.image.revision=" + commit,
                # 再試行で現在時刻だけが異なるマニフェストや、タグを失った旧版を作らない。
                "--annotation",
                "org.opencontainers.image.created=" + request["created"],
                "--export-manifest",
                str(manifest),
                f"{target}:{tag}",
                "index.json:application/json",
                *layers,
                cwd=folder,
            )
            reference = "sha256:" + digest(manifest)
            self.private()
            oras("pull", "--output", str(restored), f"{target}@{reference}")
            if (restored / "index.json").read_bytes() != index:
                raise ValueError(CORRUPT)
            verify_files(restored, data["files"], set(data["videos"]))
            if oras("resolve", f"{target}:{tag}").decode().strip() != reference:
                raise ValueError(CORRUPT)
        count = len(data["videos"])
        return (
            f"GitHub Packages の非公開設定と匿名取得の拒否を確認。版 {tag} の動画 {count} 本と"
            f"字幕・チャプター・索引の全 {len(layers) + 1} ファイルを読み戻し、照合しました。"
        )

    def expire(self, now: datetime) -> str:
        """専用タグ・発行元・種類が一致する版だけを対象に、一覧の取得後に古い版を削除する。"""
        self.private()
        path = self.resource + "/versions"
        versions = []
        page = 1
        while True:
            response = self.api.get(path, params={"per_page": 100, "page": page}).raise_for_status()
            versions.extend(response.json())
            if "next" not in response.links:
                break
            page += 1
        removed = 0
        for item in versions:
            tags = item["metadata"]["container"]["tags"]
            if len(tags) != 1 or datetime.fromisoformat(item["created_at"]) > now - timedelta(days=45):
                continue
            match = re.fullmatch(r"sha-([a-f0-9]{40})-[1-9][0-9]*-[1-9][0-9]*", tags[0])
            if not match or not re.fullmatch(r"sha256:[a-f0-9]{64}", item["name"]):
                continue
            manifest = json.loads(oras("manifest", "fetch", f"ghcr.io/{self.path}@{item['name']}"))
            annotations = manifest.get("annotations", {})
            if (
                manifest.get("artifactType") != MEDIA
                or annotations.get("org.opencontainers.image.source") != self.source
                or annotations.get("org.opencontainers.image.revision") != match[1]
            ):
                continue
            version = f"{path}/{int(item['id'])}"
            current = self.api.get(version).raise_for_status().json()
            if current["name"] == item["name"] and current["metadata"]["container"]["tags"] == tags:
                self.api.delete(version).raise_for_status()
                removed += 1
        return f"GitHub Packages で保存期間45日を満了した操作動画を {removed} 版削除しました。"


def main() -> None:
    folder = Path("build/guide-videos/ci")
    request = json.loads(Path(os.environ["GUIDE_REQUEST"]).read_bytes())
    if sys.argv[1:] == ["download"] and request["mode"] == "archive":
        import boto3

        download(boto3.client("s3"), request, folder)
        return
    with httpx.Client(
        base_url="https://api.github.com",
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]},
        timeout=30,
    ) as api:
        registry = Registry(api, os.environ["GITHUB_REPOSITORY"])
        if sys.argv[1:] == ["archive"] and request["mode"] == "archive":
            summary = registry.archive(folder, request)
        elif sys.argv[1:] == ["expire"] and request["mode"] == "expire":
            summary = registry.expire(datetime.now(UTC))
        else:
            raise ValueError(REFUSED)
    print(summary)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as output:
        print(summary, file=output)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        frame = next(
            f for f in reversed(traceback.extract_tb(error.__traceback__)) if f.filename == __file__
        )
        reason = type(error).__name__
        if isinstance(error, httpx.HTTPStatusError):
            reason += f" {error.response.status_code}"
        raise SystemExit(
            f"動画パッケージの処理に失敗しました（{frame.name}の{frame.lineno}行、{reason}）。"
        ) from None
