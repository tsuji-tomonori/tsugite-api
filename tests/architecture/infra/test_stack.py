"""CDKコンポーネントからスタック組み立て処理への逆向き依存を検出する。"""

import ast

from ..core.dependencies import dependencies, source_module
from ..core.project import ROOT


def test_components_do_not_import_the_stack():
    """CDKスタックが各コンポーネントを組み立て、コンポーネントからスタックを参照しない。"""
    package = ROOT / "packages/infra/src"
    assert (package / "stack.py").is_file()
    errors = []
    for path in package.rglob("*.py"):
        if path == package / "stack.py":
            continue
        module = source_module(path.relative_to(ROOT))
        for line, imported in dependencies(ast.parse(path.read_bytes()), module.rpartition(".")[0]):
            if imported.split(".")[:2] == ["src", "stack"]:
                errors.append(f"{path.relative_to(ROOT)}:{line}: {imported}")
    assert not errors, errors


def test_cdk_description_assertion_is_present():
    """CDKの回帰テストに全リソースの用途を検査するアサーションが存在する。"""
    source = ROOT / "packages/infra/tests/test_cdk_regression.py"
    tests = {
        node.name: node
        for node in ast.parse(source.read_bytes()).body
        if isinstance(node, ast.FunctionDef)
    }
    body = tests["test_every_resource_has_description"]
    calls = {ast.unparse(node.func) for node in ast.walk(body) if isinstance(node, ast.Call)}
    assert {"Template.from_stack", "template.all_resources", "Match.string_like_regexp"} <= calls
    assert any(isinstance(node, ast.Constant) and node.value == "Description" for node in ast.walk(body))
