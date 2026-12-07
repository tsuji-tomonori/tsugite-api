"""採取条件と実装テストの実行記録から未実行・重複・失敗を検出する。"""

import argparse
import subprocess
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from packages.tools.testing.requirement_evidence import replay_functions
from tests.formal.sample import COUNT, DOMAINS, ROOT, SEED


def verify_samples(report: Path, sha: str) -> None:
    drivers = replay_functions(ROOT.parents[1])
    suites = list(ElementTree.parse(report).iter("testsuite"))
    if len(suites) != 1 or suites[0].get("name") != f"formal-{sha}":
        raise ValueError("再生証跡の対象コミットが一致しません")
    for domain in DOMAINS:
        if not drivers.get(domain):
            raise ValueError(f"{domain}: 再生先がありません")
    expected = {
        f"{node}[{domain}.seed{SEED}-{index}]"
        for domain in DOMAINS
        for node in drivers[domain]
        for index in range(COUNT)
    }
    observed: Counter[str] = Counter()
    for case in suites[0].iter("testcase"):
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
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    verify_samples(parser.parse_args().report, sha)
