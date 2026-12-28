"""隔離したブラウザー試験用に、当該コミットの動画をローカルのS3互換読取口で返す。"""

import json
import os
import shutil
import subprocess
import threading
from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from tests.support.portal_server import ROOT, serve_portal

CASES = (
    ("利用チーム", "04", "apply-3", "catalog"),
    ("提供チーム", "09", "review-1", "inbox"),
    ("管理者", "17", "member-3", "members"),
)


def sample(folder: Path) -> dict:
    """通常のテストでは短い無音の単色映像で読取・字幕・シークを検査する。"""
    clip = folder / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=blue:s=320x180:d=15",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        ],
        check=True,
    )
    data = {
        "schema": 2,
        "full": True,
        "commit": "e" * 40,
        "run": "a" * 32,
        "cuts": {},
        "videos": {},
        "files": {},
    }
    for (_, chapter, step, route), role in zip(CASES, ("consumer", "provider", "admin"), strict=True):
        path = folder / f"{chapter}.mp4"
        path.hardlink_to(clip)
        key = "first-" + chapter
        data["cuts"][chapter] = [
            {"id": key, "text": "最初の操作", "route": "home"},
            {"id": step, "text": f"手順を確認　{chapter}", "route": route},
        ]
        data["videos"][chapter] = {
            "roles": [role],
            "edition": chapter,
            "duration_ms": 15000,
            "steps": {key: 0, step: 2100},
        }
        data["files"][path.name] = {
            "bytes": path.stat().st_size,
            "sha256": sha256(path.read_bytes()).hexdigest(),
        }
    (folder / "index.json").write_text(json.dumps(data))
    return data


def playback_data(tmp_path: Path) -> tuple[Path, dict]:
    """リリース時は検証済みの実映像と配備した画面の版の一致を必須にする。"""
    if release := os.getenv("TSUGITE_GUIDE_PLAYBACK"):
        folder = Path(release)
        data = json.loads((folder / "index.json").read_bytes())
        entry = json.loads((ROOT / "packages/frontend/dist/entry.json").read_bytes())
        assert data["commit"] == entry["guide_revision"] == os.environ["TSUGITE_GUIDE_REVISION"]
        assert data["full"] and len(data["videos"]) == 28
        return folder, data
    return tmp_path, sample(tmp_path)


@contextmanager
def playback_portal(tmp_path: Path):
    folder, data = playback_data(tmp_path)
    revision = data["commit"]
    static = folder / "dist"
    if not static.is_dir():
        static = shutil.copytree(ROOT / "packages/frontend/dist", tmp_path / "dist")
    entry = static / "entry.json"
    if folder == tmp_path:
        entry.write_text(json.dumps({**json.loads(entry.read_bytes()), "guide_revision": revision}))
    assert json.loads(entry.read_bytes())["guide_revision"] == revision
    base = "/movies/guide/" + revision + "/"
    files = {base + data["run"] + "/" + key: folder / key for key in [*data["files"], "index.json"]}
    state = {
        "/portal/entry.json": entry.read_bytes(),
        base + "current.json": json.dumps(
            {
                "commit": revision,
                "run": data["run"],
                "index_sha256": sha256((folder / "index.json").read_bytes()).hexdigest(),
            }
        ).encode(),
    }

    if (folder / "current.json").exists():
        state[base + "current.json"] = (folder / "current.json").read_bytes()

    class Origin(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            if self.path in state:
                value = state[self.path]
            elif self.path in files:
                with files[self.path].open("rb") as stream:
                    if bounds := self.headers.get("Range"):
                        start, stop = map(int, bounds.removeprefix("bytes=").split("-"))
                        stream.seek(start)
                        value = stream.read(stop - start + 1)
                    else:
                        value = stream.read()
            else:
                self.send_error(404)
                return
            self.send_response(206 if "Range" in self.headers else 200)
            self.send_header("Content-Length", str(len(value)))
            self.end_headers()
            self.wfile.write(value)

    with ThreadingHTTPServer(("127.0.0.1", 0), Origin) as origin:
        thread = threading.Thread(target=origin.serve_forever, daemon=True)
        thread.start()
        env = {
            **{k: v for k, v in os.environ.items() if not k.startswith(("AWS_", "GH_", "GITHUB_"))},
            "TSUGITE_DEMO": "1",
            "DATABASE_URL": f"sqlite:///{tmp_path}/demo.sqlite",
            "GUIDE_PORTAL_BUCKET": "portal",
            "GUIDE_VIDEO_BUCKET": "movies",
            "AWS_ENDPOINT_URL_S3": f"http://127.0.0.1:{origin.server_port}",
            "AWS_DEFAULT_REGION": "ap-northeast-1",
            "AWS_ACCESS_KEY_ID": "local",
            "AWS_SECRET_ACCESS_KEY": "local",
            "FRONTEND_DIST": str(static),
        }
        try:
            with serve_portal(env) as url:
                yield url, data, state
        finally:
            origin.shutdown()
            thread.join()
