"""Quintの実行列と意図的な違反状態を検証し、実装再生の成功記録を突き合わせる。"""

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from tests.formal.generate import decode
from tests.recovery.contracts import CASES, HERE
from tests.recovery.scenarios import recovery_cases

FORMAL = HERE.parent / "formal"
QUINT = FORMAL / "node_modules/.bin/quint"
# 正しくない状態を受け入れるまで不変条件が弱められた場合にも検査を失敗させる。
INVALID = {
    "interleavings": """kind' = "role", phase' = Map(0 -> 5, 1 -> 5), seen' = empty, allowed' = allowed,
        status' = Map(0 -> 200, 1 -> 200), committed' = actors, admins' = Set(), audits' = 2,
        checkedAt' = -1, forwarded' = 0, failures' = 0""",
    "inquiryrace": """seen' = seen, answer' = "", first' = "", commits' = 0, status' = 0,
                      pending' = Set(1, 2), done' = Set(1)""",
    "reviewrace": "done' = Set(0), history' = 2, conflict' = false, joined' = false",
    "jobdeadline": "running' = false, expired' = true, result' = \"success\", sawFailure' = true",
    "specwrite": "objects' = 2, products' = 1, audits' = 1, writing' = false",
    "boarddelivery": "history' = 2, cardDone' = true",
    "releasepair": """migrated' = true, server' = 0, pending' = false, history' = 1,
                        phase' = 5, saved' = false, verified' = false, oldReadable' = false""",
}


def generate():
    result = {}
    with TemporaryDirectory() as tmp:
        for model, invalid in INVALID.items():
            spec = FORMAL / "recovery" / (model + ".qnt")
            source = spec.read_text().rstrip().removesuffix("}")
            probe = Path(tmp, spec.name)
            probe.write_text(
                source
                + "\n  run violationTest = init.then(all {"
                + invalid
                + "}).expect(not(safe))\n}\n"
            )
            subprocess.run(
                [
                    QUINT,
                    "test",
                    probe,
                    "--seed=1",
                    "--backend=typescript",
                    "--out-itf",
                    str(Path(tmp) / (model + ".{test}.json")),
                ],
                check=True,
            )
            for run in re.findall(r"^\s*run (\w+)", source, re.M):
                case = model + "." + run
                trace = json.loads(Path(tmp, case + ".json").read_text())
                assert trace["#meta"]["status"] == "passed", case
                result[case] = decode(trace["states"])
            violation = json.loads(Path(tmp, model + ".violationTest.json").read_text())
            assert violation["#meta"]["status"] == "passed", model
    assert result.keys() == CASES.keys(), result.keys() ^ CASES.keys()
    return result


def verify_report(report):
    expected = Counter(node for nodes in CASES.values() for node in nodes)
    observed = Counter()
    for case in ElementTree.parse(report).iter("testcase"):
        node = case.find("./properties/property[@name='nodeid']")
        assert node is not None, case.attrib
        assert all(case.find(tag) is None for tag in ("failure", "error", "skipped")), node.attrib
        observed[node.attrib["value"]] += 1
    assert observed == expected, (expected - observed, observed - expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.report:
        verify_report(args.report)
    else:
        observed = generate()
        expected = recovery_cases()
        if observed.keys() != expected.keys():
            raise SystemExit(f"復旧ケースの過不足　{sorted(observed.keys() ^ expected.keys())}")
        for name, trace in expected.items():
            if observed[name] != trace:
                raise SystemExit(f"{name}: QuintとPythonの期待状態が一致しません")
