"""CI入口からのローカル依存と、実際に読み込むサンプル資材をGitの全登録と照合する。"""

import ast
import json
import os
import posixpath
import subprocess
from collections import Counter
from fnmatch import fnmatchcase
from pathlib import PurePosixPath
from urllib.parse import quote

import yaml

from .project import ROOT
from .test_document_sources import local_link_paths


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


EXAMPLE_READERS = (
    ("packages/tools/demo/seed_marketplace.py", "catalog"),
    ("tests/support/catalog_journey.py", "openapi"),
    ("tests/e2e/aws/test_portal.py", "openapi"),
    ("packages/tools/tests/test_recovery_evidence.py", "recovery"),
    ("tests/formal/proofs/report.py", "translation"),
)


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
    for source, kind in EXAMPLE_READERS:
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
            elif kind == "recovery":
                valid = (
                    isinstance(sample, dict)
                    and sample.get("example") is True
                    and {"scenario", "source", "run", "sha"} <= sample.keys()
                )
            elif kind == "translation":
                valid = (
                    isinstance(sample, dict)
                    and {"identity", "exit", "reason", "decision"} <= sample.keys()
                )
            else:
                valid = isinstance(sample, dict) and sample.get("openapi") and sample.get("paths")
            if not valid:
                errors.append(f"{source} の {kind} 入力として使用できません: {path}")
    errors.extend(f"実行・試験・検査記録が読まないサンプル: {p}" for p in declared - consumed)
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
    consumed = {
        item
        for file, kind in EXAMPLE_READERS
        if kind in {"translation", "recovery"}
        for item in sample_reads((ROOT / file).read_text())
    }
    assert {
        "docs/examples/recovery-record.json",
        "docs/examples/recovery-action.json",
        "docs/examples/last-admin-translation.json",
    } <= consumed, "[consumed-example]"


CONVENTIONAL_RESOURCES = """
.agents/skills/*/SKILL.md
.editorconfig
.gitattributes
.githooks/*
.github/actions/*/action.yml
.github/dependabot.yml
.github/pull_request_template.md
.github/workflows/*.yml
.gitignore
.gitmessage.txt
.python-version
AGENTS.md
README.md
Taskfile.yml
deploy/README.md
deploy/aws/*.yml
docs/examples/*.json
docs/requirements/**
packages/*/pyproject.toml
packages/*/uv.lock
packages/database/alembic.ini
packages/frontend/public/index.html
packages/infra/cdk.json
packages/logging/src/tsugite_logging/py.typed
packages/model/decision-model/pyproject.toml
packages/model/decision-model/uv.lock
packages/model/licenses/*.txt
packages/**/package.json
packages/**/package-lock.json
packages/tools/vendor/git-secrets/*
pyproject.toml
tests/**/package.json
tests/**/package-lock.json
tests/e2e/pyproject.toml
tests/formal/*.qnt
tests/formal/**/*.qnt
uv.lock
""".split()


def conventional_resource(path):
    """外部ツールが名前で発見する入力と、別の全件検査が生成元を保証する出力を識別する。"""
    if path.as_posix().startswith("docs/generated/"):
        return True
    if path.as_posix().startswith("packages/backend/src/app/authorization/"):
        return path.suffix == ".cedar"
    return any(fnmatchcase(path.as_posix(), pattern) for pattern in CONVENTIONAL_RESOURCES)


def model_intermediate(path):
    """形式ケースの保存形式をPythonに限定し、外部ツール自身の設定だけを除外する。"""
    formal = PurePosixPath("tests/formal")
    return (
        path.is_relative_to(formal)
        and path.suffix.lower() in {".json", ".yaml", ".yml"}
        and path.name not in {"package.json", "package-lock.json"}
    )


def recursive_reads(source, candidates):
    """ROOT配下をrglobで束ねるビルド処理が読み込む資材を列挙する。"""
    roots = set()
    patterns = set()
    for node in ast.walk(ast.parse(source)):
        if (
            isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Div)
            and isinstance(node.left, ast.Name)
            and node.left.id == "ROOT"
            and isinstance(node.right, ast.Constant)
            and isinstance(node.right.value, str)
        ):
            roots.add(PurePosixPath(node.right.value))
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "rglob"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            patterns.add(node.args[0].value)
    return {
        candidate
        for root in roots
        for candidate in candidates
        if candidate.is_relative_to(root)
        and any(candidate.relative_to(root).match(pattern) for pattern in patterns)
    }


def resource_errors(files, contents):
    """Python実装または外部入口から到達しない非Python資材と禁止中間物を返す。"""
    paths = {PurePosixPath(path) for path in files}
    non_python = {path for path in paths if path.suffix not in {".py", ".pyi"}}
    errors = [
        f"{path}: モデル中間JSON/YAMLはPython正本へ移してください"
        for path in sorted(non_python)
        if model_intermediate(path)
    ]
    names = Counter(path.name for path in paths)
    graph = {path: set() for path in paths}
    for source in paths:
        text = contents.get(source.as_posix(), "")
        if source.suffix == ".md":
            graph[source].update(
                target
                for href in local_link_paths(text)
                if (target := PurePosixPath(posixpath.normpath(source.parent / href))) in non_python
                and target != source
            )
        for target in non_python - {source}:
            references = {target.as_posix(), os.path.relpath(target, source.parent)}
            if names[target.name] == 1:
                references.add(target.name)
            if any(reference in text for reference in references):
                graph[source].add(target)
        for suffix in (".css", ".js"):
            sibling = source.with_suffix(suffix)
            if sibling in non_python and (
                f'with_suffix("{suffix}")' in text or f"with_suffix('{suffix}')" in text
            ):
                graph[source].add(sibling)
        if source.suffix in {".py", ".pyi"}:
            graph[source].update(recursive_reads(text, non_python))

    reachable = {path for path in paths if path.suffix in {".py", ".pyi"} or conventional_resource(path)}
    pending = list(reachable)
    while pending:
        source = pending.pop()
        for target in graph[source] - reachable:
            reachable.add(target)
            pending.append(target)
    errors.extend(
        f"{path}: 起動・ビルド・配備・テスト・生成元から到達できません"
        for path in sorted(non_python - reachable)
    )
    return errors


def test_all_non_python_files_have_consumers():
    """Git追跡下の全非Python資材を入口と参照からたどり、孤立物とモデル中間物を拒否する。"""
    names = [
        path
        for path in subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
        if path
    ]
    contents = {}
    for name in names:
        try:
            contents[name] = (ROOT / name).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            contents[name] = ""
    assert not (errors := resource_errors(names, contents)), "\n".join(errors)


def test_unreferenced_and_cyclic_resources_are_rejected():
    """参照のない資材と相互参照だけの孤立群を拒否し、Pythonから読む資材だけを認める。"""
    files = {"main.py", "used.css", "unused.css", "first.css", "second.css"}
    contents = {
        "main.py": 'asset = Path("used.css")',
        "first.css": '@import "second.css";',
        "second.css": '@import "first.css";',
    }
    assert resource_errors(files, contents) == [
        "first.css: 起動・ビルド・配備・テスト・生成元から到達できません",
        "second.css: 起動・ビルド・配備・テスト・生成元から到達できません",
        "unused.css: 起動・ビルド・配備・テスト・生成元から到達できません",
    ]

    rule = "docs/dev-rules/frontend/利用状態が表示される.md"
    encoded = quote(rule)
    assert resource_errors({"README.md", rule}, {"README.md": f"[ルール]({encoded})"}) == []
    assert resource_errors({"README.md", rule}, {"README.md": f"`{encoded}`"}) == [
        f"{rule}: 起動・ビルド・配備・テスト・生成元から到達できません"
    ]

    files = {"build.py", "assets/direct.css", "assets/nested/bundled.css", "outside.css"}
    contents = {"build.py": 'source = ROOT / "assets"\nfor path in source.rglob("*.css"): pass'}
    assert resource_errors(files, contents) == [
        "outside.css: 起動・ビルド・配備・テスト・生成元から到達できません",
    ]


def test_model_intermediates_are_rejected_and_tool_inputs_remain():
    """形式ケースJSONを拒否し、ワークフロー・静的入口・ロックファイルを必要資材として認める。"""
    files = {
        ".github/workflows/check.yml",
        "packages/frontend/public/index.html",
        "tests/formal/package.json",
        "tests/formal/package-lock.json",
        "tests/formal/cases.json",
    }
    assert resource_errors(files, {}) == [
        "tests/formal/cases.json: モデル中間JSON/YAMLはPython正本へ移してください",
        "tests/formal/cases.json: 起動・ビルド・配備・テスト・生成元から到達できません",
    ]
