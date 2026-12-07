"""二つのコミットで商品OpenAPIを同じ条件で生成し、実行時間と出力を比較する。"""

import argparse
import hashlib
import math
import os
import platform
import statistics
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory

MEASURE = """
from pathlib import Path
from sys import argv
from time import perf_counter_ns
from packages.tools.design.sample_openapi import generate

start = perf_counter_ns()
generate(Path(argv[1]))
print(perf_counter_ns() - start)
"""


def measure(directory):
    with TemporaryDirectory() as destination:
        env = dict(
            os.environ,
            PYTHONHASHSEED="0",
            PYTHONPATH=os.pathsep.join(
                str(path) for path in sorted((directory / "packages").glob("*/src"))
            ),
        )
        elapsed = int(
            check_output(
                [sys.executable, "-B", "-c", MEASURE, destination], cwd=directory, env=env, text=True
            )
        )
        files = sorted(Path(destination).glob("*.yaml"))
        if not files or elapsed <= 0:
            raise ValueError("処理件数または測定時間が0です")
        digest = hashlib.sha256()
        for file in files:
            digest.update(file.name.encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
        return elapsed / 1_000_000, (len(files), digest.hexdigest())


def compare(baseline, candidate, threshold):
    if len(baseline) != len(candidate) or len(baseline) < 2:
        raise ValueError("同じ試行数で各版2回以上の測定が必要です")
    if not 0 < threshold < 100 or not all(math.isfinite(t) and t > 0 for t in [*baseline, *candidate]):
        raise ValueError("測定時間または判定幅が不正です")
    changes = [100 * (b - c) / b for b, c in zip(baseline, candidate, strict=True)]
    if min(changes) >= threshold:
        return "改善", changes
    if max(changes) <= -threshold:
        return "悪化", changes
    return "判定保留", changes


def run(directories, trials, threshold):
    if trials < 2 or not 0 < threshold < 100:
        raise ValueError("各版2回以上、判定幅は0%を超え100%未満にしてください")
    inputs = []
    generators = []
    for label, directory in zip(("基準版", "候補版"), directories, strict=True):
        if check_output(["git", "status", "--porcelain"], cwd=directory):
            raise ValueError(f"{directory}: 作業ツリーに未コミットの変更があります")
        sha, source, lock, generator = check_output(
            [
                "git",
                "rev-parse",
                "HEAD",
                "HEAD:packages/sample_api/src",
                "HEAD:uv.lock",
                "HEAD:packages/tools/design/sample_openapi.py",
            ],
            cwd=directory,
            text=True,
        ).splitlines()
        generators.append(generator)
        inputs.append((source, lock))
        print(f"{label}　{sha}　商品実装 {source}　依存ロック {lock}")
    if inputs[0] != inputs[1]:
        raise ValueError("商品実装または依存ロックが異なります")
    print(
        f"Python {platform.python_version()}　{platform.platform()}　PyYAML {version('PyYAML')}　FastAPI {version('fastapi')}"
    )
    print(
        f"各版1回の予熱を除外。毎回新しいプロセス・空の出力先・固定ハッシュシード。"
        f"全ペアで同方向に{threshold:g}%以上の差があれば改善または悪化。単位 ms。"
    )
    expected = None
    samples: tuple[list[float], list[float]] = ([], [])
    for trial in range(trials + 1):
        for side in (0, 1) if trial % 2 == 0 else (1, 0):
            elapsed, output = measure(directories[side])
            if expected is None:
                expected = output
                print(f"処理件数 {output[0]}　ファイル名・内容のSHA-256 {output[1]}")
            if output != expected:
                raise ValueError("出力ファイル名・内容または処理件数が一致しません")
            if trial:
                samples[side].append(elapsed)
                print(f"{trial}回目　{('基準版', '候補版')[side]}　{elapsed:.6f}")
    verdict, changes = compare(*samples, threshold)
    if generators[0] == generators[1]:
        verdict = "判定保留（生成器が同一）"
    for label, times in zip(("基準版", "候補版"), samples, strict=True):
        print(
            f"{label}　{len(times)}回　中央値 {statistics.median(times):.6f} ms　"
            f"最小 {min(times):.6f} ms　最大 {max(times):.6f} ms"
        )
    print(f"各ペアの短縮率(%) {', '.join(f'{v:.4f}' for v in changes)}　判定 {verdict}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="基準版のクリーンな作業ツリー")
    parser.add_argument("candidate", type=Path, help="候補版のクリーンな作業ツリー")
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--threshold", type=float, default=5)
    args = parser.parse_args(argv)
    try:
        run((args.baseline.resolve(), args.candidate.resolve()), args.trials, args.threshold)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"比較不成立　{exc}\n")


if __name__ == "__main__":
    main()
