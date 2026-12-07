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
STEPS = 10
DOMAINS = (
    "audience",
    "credentials",
    "entitlement",
    "email",
    "exchange",
    "notifications",
    "quota",
    "retirement",
    "versionmigration",
)


def trace_states(path: Path, model: Path) -> list[dict[str, Any]]:
    trace = json.loads(path.read_text(encoding="utf-8"))
    meta = trace["#meta"]
    states = trace["states"]
    if meta.get("status") != "ok" or Path(meta["source"]).name != model.name:
        raise ValueError(f"{model.name}: 指定モデルの成功した履歴ではありません")
    if [state["#meta"]["index"] for state in states] != list(range(STEPS + 1)):
        raise ValueError(f"{model.name}: 初期状態から{STEPS}操作までの連続した履歴が必要です")
    return [decode(state) for state in states]


@cache
def sample(quint: str, seed: int = SEED, count: int = COUNT) -> dict[str, list[dict[str, Any]]]:
    cases = {}
    with TemporaryDirectory() as tmp:
        for domain in DOMAINS:
            directory = Path(tmp) / domain
            directory.mkdir()
            model = ROOT / f"{domain}.qnt"
            subprocess.run(
                [
                    quint,
                    "run",
                    model,
                    "--backend=typescript",
                    f"--seed={seed}",
                    f"--max-samples={count}",
                    f"--n-traces={count}",
                    f"--max-steps={STEPS}",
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
                cases[f"{domain}.seed{seed}-{i}"] = trace_states(path, model)
    return cases
