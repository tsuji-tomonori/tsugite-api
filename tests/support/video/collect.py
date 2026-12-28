"""選んだ業務のブラウザー試験だけを分割実行し、同一実行の合格した素材に限定する。"""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

from tests.support.video.plan import Shot


def collect(root: Path, shots: tuple[Shot, ...], jobs: int) -> None:
    """プロセスごとの新規DBとJUnitを使う。撮影時は本番の設定・秘密・失敗の詳細を継承しない。"""
    env = {
        k: os.environ[k]
        for k in ("PATH", "HOME", "LANG", "CHROMIUM_PATH", "PLAYWRIGHT_BROWSERS_PATH")
        if k in os.environ
    }
    env["TSUGITE_VIDEO_RUN"] = str(root)
    (root / "selection.json").write_text(json.dumps([s.key for s in shots]))
    nodes = sorted({s.node for s in shots})
    (root / "db").mkdir()
    workers = min(len(nodes), jobs)

    def worker(number: int) -> int:
        report = root / f"part{number}.xml"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "tests.support.video.capture",
                f"--basetemp={root / 'db' / str(number)}",
                f"--junitxml={report}",
                "--tb=no",
                "--show-capture=no",
                "-rN",
                *nodes[number::workers],
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode and report.is_file():
            for case in ElementTree.parse(report).iter("testcase"):
                if not any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
                    continue
                props = {p.get("name"): p.get("value") for p in case.iter("property")}
                node = props.get("nodeid")
                if node in nodes:
                    print(node, props.get("video_failure", "試験不成立"), flush=True)
        return result.returncode

    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(worker, range(workers)))
    if any(results):
        raise ValueError("隔離ブラウザー試験が合格しませんでした")
