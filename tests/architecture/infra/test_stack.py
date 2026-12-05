"""CDKコンポーネントからスタック組み立て処理への逆向き依存を検出する。"""

import ast

from packages.infra.tests.conftest import cdk_test_assets as cdk_test_assets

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


def test_lambda_handlers_use_trace_context(tmp_path, cdk_test_assets):
    """合成した全アプリ関数の実際の入口に、共通のログコンテキストが設定されている。"""
    from aws_cdk import App
    from aws_cdk.assertions import Template

    from packages.infra.src.stack import CatalogStack

    template = Template.from_stack(CatalogStack(App(outdir=str(tmp_path / "out")), "TsugiteApi"))
    functions = template.find_resources("AWS::Lambda::Function")
    mail = functions.pop("OpsBatchMailA5F41C26")["Properties"]
    assert mail["Handler"] == "notify.notify"
    assert mail["LoggingConfig"]["LogFormat"] == "JSON"
    groups = {f["Properties"]["LoggingConfig"]["LogGroup"]["Ref"] for f in functions.values()}
    assert len(groups) == 1
    assert mail["LoggingConfig"]["LogGroup"]["Ref"] not in groups
    managed = {
        "BucketNotificationsHandler050a0587b7544547bf325f094a3db8347ECC3691": "index.handler",
        "SchemaProviderframeworkonEvent33CC9CF6": "framework.onEvent",
        "CustomCDKBucketDeployment8693BB64968944B69AAFB0CC9EB8756C512MiB6723FB92": "index.handler",
    }
    for identifier, function in functions.items():
        props = function["Properties"]
        assert props["LoggingConfig"]["LogFormat"] == "JSON"
        target = props["Handler"]
        if managed.get(identifier) == target:
            continue
        module, name = target.rsplit(".", 1)
        (path,) = (ROOT / "packages").glob("*/src/" + module.replace(".", "/") + ".py")
        assert any(
            isinstance(node, ast.FunctionDef)
            and node.name == name
            and any(
                ast.unparse(deco) in {"lambda_entry", "logged_model"} for deco in node.decorator_list
            )
            or isinstance(node, ast.Assign)
            and any(ast.unparse(t) == name for t in node.targets)
            and isinstance(node.value, ast.Call)
            and ast.unparse(node.value.func) == "lambda_entry"
            for node in ast.parse(path.read_bytes()).body
        ), target
