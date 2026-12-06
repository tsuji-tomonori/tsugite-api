"""CI入口からのローカル依存と、実際に読み込むサンプル資材をGitの全登録と照合する。"""

import ast
import json
import subprocess
from pathlib import PurePosixPath

import yaml

from .project import ROOT


def local_actions(definition):
    jobs = definition.get("jobs", {}).values()
    steps = [step for job in jobs for step in job.get("steps", [])]
    steps.extend(definition.get("runs", {}).get("steps", []))
    for node in [*jobs, *steps]:
        value = node.get("uses", "")
        if value.startswith("./"):
            path = PurePosixPath(value)
            if path.parent != PurePosixPath(".github/workflows"):
                path = path / "action.yml"
            yield path.as_posix()


def workflow_errors(definitions):
    pending = []
    for path, definition in definitions.items():
        if not path.startswith(".github/workflows/"):
            continue
        events = definition.get("on", ())
        events = (events,) if isinstance(events, str) else events
        if set(events) - {"workflow_call"}:
            pending.append(path)
    used = set()
    errors = []
    while pending:
        path = pending.pop()
        if path in used:
            continue
        used.add(path)
        for target in local_actions(definitions[path]):
            if target in definitions:
                pending.append(target)
            else:
                errors.append(f"{path} の uses 参照先がありません: {target}")
    errors.extend(f"CIの起動イベントから到達できません: {path}" for path in definitions.keys() - used)
    return sorted(errors)


def sample_reads(source):
    reads = set()
    for call in ast.walk(ast.parse(source)):
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
            continue
        if call.func.attr in {"read_text", "read_bytes"}:
            args = [call.func.value]
        elif call.func.attr == "set_input_files":
            args = call.args
        else:
            continue
        for arg in args:
            if not isinstance(arg, ast.BinOp) or not isinstance(arg.op, ast.Div):
                continue
            if not isinstance(arg.left, ast.Name) or arg.left.id != "ROOT":
                continue
            if isinstance(arg.right, ast.Constant) and isinstance(arg.right.value, str):
                value = arg.right.value
                if value.startswith("docs/examples/") and ".." not in PurePosixPath(value).parts:
                    reads.add(value)
    return reads


def test_local_actions_and_samples_have_consumers():
    """登録された再利用ワークフロー・アクションとサンプルが、実行入口から参照されることを確かめる。"""
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    definitions = {
        path: yaml.load((ROOT / path).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        for path in names
        if path.startswith((".github/workflows/", ".github/actions/"))
        and path.endswith((".yml", ".yaml"))
    }
    errors = workflow_errors(definitions)
    declared = {p for p in names if p.startswith("docs/examples/")}
    consumed = set()
    for source, kind in (
        ("packages/tools/demo/seed_marketplace.py", "catalog"),
        ("tests/support/catalog_journey.py", "openapi"),
        ("tests/e2e/aws/test_portal.py", "openapi"),
    ):
        for path in sample_reads((ROOT / source).read_text(encoding="utf-8")):
            consumed.add(path)
            if path not in declared:
                errors.append(f"{source} が読むサンプルがGitにありません: {path}")
                continue
            sample = json.loads((ROOT / path).read_text(encoding="utf-8"))
            if kind == "catalog":
                valid = (
                    isinstance(sample, list)
                    and sample
                    and all(
                        isinstance(row, dict) and {"name", "slug", "method", "path"} <= row.keys()
                        for row in sample
                    )
                )
            else:
                valid = isinstance(sample, dict) and sample.get("openapi") and sample.get("paths")
            if not valid:
                errors.append(f"{source} の {kind} 入力として使用できません: {path}")
    errors.extend(f"デモ登録・画面操作・AWS試験が読まないサンプル: {p}" for p in declared - consumed)
    assert not errors, "\n".join(sorted(errors))


def test_reusable_workflows_require_reachable_callers():
    """孤立した循環参照と呼出先の削除を検出し、イベントを持つ入口から到達する連鎖を認める。"""
    start, first, second = (f".github/workflows/{name}.yml" for name in ("start", "first", "second"))

    def caller(event, target):
        return {"on": [event], "jobs": {"run": {"uses": "./" + target}}}

    files = {first: caller("workflow_call", second), second: caller("workflow_call", first)}
    assert len(workflow_errors(files)) == 2
    files[second] = {"on": "workflow_call", "jobs": {}}
    files[start] = caller("push", first)
    assert workflow_errors(files) == []
    del files[second]
    assert workflow_errors(files) == [f"{first} の uses 参照先がありません: {second}"]


def test_sample_references_require_real_input_operations():
    """単なる文字列・出力専用・別の一時ファイルをサンプルの利用実績に含めない。"""
    source = """
label = "docs/examples/unused.json"
(ROOT / "docs/examples/output.json").write_text("")
(tmp / "docs/examples/bindings.json").read_text()
content = (ROOT / "docs/examples/data.json").read_bytes()
input.set_input_files(ROOT / "docs/examples/stock.json")
"""
    assert sample_reads(source) == {"docs/examples/data.json", "docs/examples/stock.json"}
