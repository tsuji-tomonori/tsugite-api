"""関数・クラスの表記と、実装に使うドメイン用語を検査する。"""

import ast
import re

from packages.tools.design.requirement_terms import VOCABULARY
from tests.architecture.frontend.javascript_vocabulary import errors as javascript_errors

from .project import ROOT, project_files

FUNCTION = re.compile(r"(?:__[a-z][a-z0-9_]*__|_{0,2}[a-z][a-z0-9]*(?:_[a-z0-9]+)*_?)")
CLASS = re.compile(r"_{0,2}[A-Z][A-Za-z0-9]*")
EXTERNAL_NAMES = {
    ("packages/backend/src/app/core/chat_jobs.py", "DynamoResource", "Table"),
    ("tests/e2e/aws/https_stock.py", "Stock", "do_HEAD"),
    ("tests/e2e/aws/https_stock.py", "Stock", "do_GET"),
    ("tests/e2e/aws/https_stock.py", "Stock", "do_POST"),
    ("tests/e2e/browser/test_api_docs.py", "Delivery", "do_HEAD"),
    # BaseHTTPRequestHandler がHTTPメソッド名で呼び出す外部規約。
    ("tests/support/video/playback.py", "Origin", "do_GET"),
    ("tests/e2e/browser/test_api_docs.py", "Delivery", "do_GET"),
    ("tests/e2e/browser/test_api_docs.py", "Delivery", "do_POST"),
    # 公開OpenAPIで参照される入力スキーマの名称を維持する。
    ("packages/backend/src/app/schemas/directory.py", "", "Membership"),
}


def identifier_errors(path, source, aliases):
    tree = ast.parse(source, filename=path)
    owners = {
        child: parent.name
        for parent in ast.walk(tree)
        if isinstance(parent, ast.ClassDef)
        for child in parent.body
    }
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        name = node.name
        if (path, owners.get(node, ""), name) in EXTERNAL_NAMES:
            continue
        pattern = CLASS if isinstance(node, ast.ClassDef) else FUNCTION
        if not pattern.fullmatch(name):
            yield f"{path}:{node.lineno} {name} の表記を確認してください"
        if path.startswith("packages/") and "/tests/" not in path:
            words = re.sub(r"([A-Z])([A-Z][a-z])", r"\1_\2", name)
            words = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", words).lower()
            for alias, canonical in aliases.items():
                if f"_{alias}_" in f"_{words}_":
                    yield f"{path}:{node.lineno} {name} の {alias} には {canonical} を使用してください"


def test_python_identifiers_follow_vocabulary():
    """実装の関数・クラスは共通英語名を使い、テストと型定義を含む全宣言が命名規則に従う。"""
    aliases = {
        alias: term["english"] for term in VOCABULARY.values() for alias in term.get("aliases", [])
    }
    errors = [
        message
        for extension in (".py", ".pyi")
        for path in project_files(ROOT, extension)
        for message in identifier_errors(
            path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8"), aliases
        )
    ]
    assert not errors, "\n" + "\n".join(errors)


def test_identifier_rules_detect_nested_and_async_declarations():
    """非同期関数・入れ子クラス・複数形・複合語を検査し、無関係な部分一致を除く。"""
    source = (
        "async def loadProducts():\n    class bad_name: pass\n"
        "class APIKeyBundle: pass\ndef load_products(): pass\ndef load_production(): pass\n"
    )
    errors = list(
        identifier_errors("packages/example.py", source, {"products": "asset", "api_key": "portal_key"})
    )
    assert len(errors) == 5
    assert any("bad_name" in line for line in errors)
    assert any("APIKeyBundle" in line and "portal_key" in line for line in errors)
    assert any("load_products" in line and "asset" in line for line in errors)
    assert not any("load_production" in line for line in errors)


def test_javascript_identifier_rules_use_python_vocabulary():
    """JavaScriptの宣言名もPython正本の旧表記を検出し、無関係な部分一致を除く。"""
    declarations = [
        {"name": "loadProducts", "path": "packages/example.js", "line": 3},
        {"name": "loadProduction", "path": "packages/example.js", "line": 4},
    ]
    found = javascript_errors(declarations, {"products": "asset"})
    assert found == ["packages/example.js:3 loadProducts の products には asset を使用してください"]
