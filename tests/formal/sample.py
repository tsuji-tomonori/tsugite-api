"""固定seedで採取した操作列を実装テストに直接渡し、再生結果を照合する。"""

import json
import subprocess
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from tests.formal.generate import ROOT, decode

SEED = 37
COUNT = 8
DOMAINS = (
    "audience",
    "credentials",
    "entitlement",
    "email",
    "exchange",
    "notifications",
    "quota",
    "retirement",
)


@cache
def sample(quint: str, seed: int = SEED, count: int = COUNT) -> dict[str, list[dict[str, Any]]]:
    cases = {}
    with TemporaryDirectory() as tmp:
        for domain in DOMAINS:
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
