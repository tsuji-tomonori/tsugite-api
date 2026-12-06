"""Quintの実行履歴を再生成し、pytestが読む入力と期待状態の差分を検出する。"""

import argparse
import difflib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

if __name__ == "__main__":
    from cases import CASES
else:
    from tests.formal.cases import CASES

ROOT = Path(__file__).resolve().parent


def decode(value: Any) -> Any:
    if isinstance(value, dict):
        if set(value) == {"#set"}:
            return {
                "#set": sorted(
                    (decode(v) for v in value["#set"]), key=lambda v: json.dumps(v, sort_keys=True)
                )
            }
        if set(value) == {"#bigint"}:
            return int(value["#bigint"])
        return {key: decode(item) for key, item in value.items() if key != "#meta"}
    if isinstance(value, list):
        return [decode(item) for item in value]
    return value


def generate(quint: str, directory: Path) -> dict[str, list[dict[str, Any]]]:
    cases = {}
    for model in sorted(ROOT.glob("*.qnt")):
        work = directory / model.stem
        work.mkdir()
        ir = work / "model.json"
        subprocess.run([quint, "parse", model, "--out", ir], check=True)
        module = next(m for m in json.loads(ir.read_text())["modules"] if m["name"] == model.stem)
        runs = {d["name"] for d in module["declarations"] if d.get("qualifier") == "run"}
        if not runs or any(not name.endswith("Test") for name in runs):
            raise ValueError(f"{model}: 実行可能な名前付きケースが必要です")
        subprocess.run(
            [
                quint,
                "test",
                model,
                "--backend=typescript",
                "--seed=1",
                "--out-itf",
                work / "{test}.itf.json",
            ],
            check=True,
        )
        for name in sorted(runs):
            trace = json.loads((work / f"{name}.itf.json").read_text())
            states = decode(trace["states"])
            if trace["#meta"]["status"] != "passed" or len(states) < 2:
                raise ValueError(f"{model}:{name}: 完了した操作列がありません")
            cases[f"{model.stem}.{name}"] = states
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quint", default="quint")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        generated = generate(args.quint, Path(tmp))
    if generated != CASES:
        expected = json.dumps(CASES, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        actual = json.dumps(generated, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        print(
            "".join(
                difflib.unified_diff(
                    expected.splitlines(True),
                    actual.splitlines(True),
                    fromfile="a/tests/formal/cases.py",
                    tofile="b/Quintの実行結果",
                )
            )
        )
        raise SystemExit("Pythonの要件ケースとQuintの実行結果に差分があります")
