"""テスト用ポータルを起動する。"""

import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
DEMO_ORIGINS: set[str] = set()


@contextmanager
def serve_portal(env, *, log=None, root=ROOT, python=sys.executable, migrate=True):
    # 撮影専用の子プロセスでは、指定の一時領域に新規作成する架空DBしか起動しない。
    import os

    recording = os.getenv("TSUGITE_VIDEO_RUN")
    if recording:
        from tests.support.video.capture import check_demo

        check_demo(env, Path(recording))
        log = subprocess.DEVNULL
    if migrate:
        subprocess.run(
            [python, "-m", "alembic", "-c", "packages/database/alembic.ini", "upgrade", "head"],
            cwd=root,
            env=env,
            check=True,
        )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [python, "-m", "uvicorn", "app.main:app", "--port", str(port)],
        cwd=root,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        # 全編の並行撮影中も、起動に失敗した子プロセスと準備中のサーバーを区別する。
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError("ポータルが起動前に終了しました")
            try:
                with urlopen(url + "/api/health", timeout=0.5) as r:
                    if r.status == 200:
                        break
            except OSError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("ポータルが起動しませんでした")
        if recording:
            DEMO_ORIGINS.add(url)
        yield url
    finally:
        DEMO_ORIGINS.discard(url)
        proc.terminate()
        proc.wait(timeout=10)
