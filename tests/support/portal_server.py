"""テスト用ポータルを起動する。"""

import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]


@contextmanager
def serve_portal(env, *, log=None, root=ROOT, python=sys.executable, migrate=True, startup_timeout=10):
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
        deadline = time.monotonic() + startup_timeout
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"ポータルが起動中に終了しました（終了コード {proc.returncode}）")
            try:
                with urlopen(url + "/api/health", timeout=0.5) as r:
                    if r.status == 200:
                        break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("ポータルが起動しませんでした")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)
