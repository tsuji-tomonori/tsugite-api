"""有限モデルから固定seedで操作列を採取し、実装が再生する期待状態を保存する。"""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from generate import ROOT, decode


def sample(quint: str, seed: int, count: int) -> dict:
    cases = {}
    domains = (
        "audience",
        "credentials",
        "entitlement",
        "email",
        "exchange",
        "notifications",
        "quota",
        "retirement",
    )
    with TemporaryDirectory() as tmp:
        for domain in domains:
            directory = Path(tmp) / domain
            directory.mkdir()
            subprocess.run(
                [
                    quint,
                    "run",
                    ROOT / f"{domain}.qnt",
                    "--backend=typescript",
                    f"--seed={seed}",
                    f"--max-samples={count}",
                    f"--n-traces={count}",
                    "--max-steps=10",
                    "--invariant=safe",
                    "--out-itf",
                    directory / "trace.itf.json",
                ],
                check=True,
            )
            traces = sorted(directory.glob("*.json"))
            if len(traces) != count:
                raise ValueError(f"{domain}: 操作列は{len(traces)}件です。{count}件必要です")
            for i, path in enumerate(traces):
                states = decode(json.loads(path.read_text(encoding="utf-8"))["states"])
                if len(states) < 2:
                    raise ValueError(f"{domain}: 操作のない履歴です")
                cases[f"{domain}.seed{seed}-{i}"] = states
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quint", required=True)
    parser.add_argument("--seed", type=int, default=37)
    parser.add_argument("--count", type=int, default=8)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(sample(args.quint, args.seed, args.count), indent=2) + "\n", encoding="utf-8"
    )
