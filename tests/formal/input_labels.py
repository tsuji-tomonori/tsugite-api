"""Quintで評価した入力項目ごとの真理値表を、表示テストの入力として保存・照合する。"""

import argparse
import json
import subprocess
from pathlib import Path
from xml.etree import ElementTree

FORMAL = Path(__file__).resolve().parent
MODEL = FORMAL / "compositions/inputlabels.qnt"
CASES = FORMAL / "input_labels.json"


def evaluate(quint, expression):
    result = subprocess.run(
        [quint, "repl", "--backend=typescript", "--quiet", "--require", f"{MODEL}::inputlabels"],
        input=expression + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def check_report(report):
    expected = {f"test_model_input_label[{key}]" for key in json.loads(CASES.read_text())}
    passed = {
        case.get("name")
        for case in ElementTree.parse(report).iter("testcase")
        if case.get("name", "").startswith("test_model_input_label[")
        and all(case.find(status) is None for status in ("skipped", "failure", "error"))
    }
    if not expected or expected != passed:
        raise SystemExit(f"入力項目の実行結果が一致しません: {sorted(expected ^ passed)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quint", default=FORMAL / "node_modules/.bin/quint")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.report:
        check_report(args.report)
        raise SystemExit(0)
    rows = dict(zip(evaluate(args.quint, "inputKeys"), evaluate(args.quint, "examples"), strict=True))
    generated = (
        "{\n"
        + ",\n".join(f"  {json.dumps(key)}: {json.dumps(row)}" for key, row in sorted(rows.items()))
        + "\n}\n"
    )
    schema = ['"""Quintの入力項目仕様から生成した必須条件の分類。"""']
    for group in ("mandatory", "conditional", "parameters"):
        schema.extend(["", group.upper() + " = {"])
        schema.extend(f'    "{name}",' for name in sorted(evaluate(args.quint, group)))
        schema.append("}")
    frontend = FORMAL.parents[1] / "packages/frontend/src/web_app/content/input_schema.py"
    for path, content in ((CASES, generated), (frontend, "\n".join(schema) + "\n")):
        if args.write:
            path.write_text(content, encoding="utf-8")
        elif path.read_text(encoding="utf-8") != content:
            raise SystemExit(f"{path.name} を input_labels.py --write で再生成してください")
