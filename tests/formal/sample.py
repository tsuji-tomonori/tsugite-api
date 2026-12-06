"""固定seedで採取した操作列を実装テストに直接渡し、再生結果を照合する。"""

import argparse
import json
import subprocess
from collections import Counter
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from packages.tools.testing.requirement_evidence import replay_functions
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
def sample(quint: str, seed: int = SEED, count: int = COUNT) -> dict:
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


def verify_samples(report: Path) -> None:
    drivers = replay_functions(ROOT.parents[1])
    expected = {
        f"{node}[{domain}.seed{SEED}-{index}]"
        for domain in DOMAINS
        for node in drivers[domain]
        for index in range(COUNT)
    }
    observed = Counter()
    for case in ElementTree.parse(report).iter("testcase"):
        prop = case.find("./properties/property[@name='nodeid']")
        name = case.get("name", "")
        if ".seed" not in name:
            continue
        if prop is None or any(case.find(tag) is not None for tag in ("error", "failure", "skipped")):
            raise ValueError(f"採取ケースが成功していません　{name}")
        node = prop.attrib["value"]
        if node.rsplit("::", 1)[-1] != name:
            raise ValueError(f"テスト名と実行IDが一致しません　{name} {node}")
        observed[node] += 1
    if observed != Counter(expected):
        missing = Counter(expected) - observed
        extra = observed - Counter(expected)
        raise ValueError(f"採取ケースの実行件数が一致しません　不足 {dict(missing)}／過剰 {dict(extra)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    verify_samples(parser.parse_args().report)
