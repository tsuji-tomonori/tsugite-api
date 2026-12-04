"""配布するアプリケーションの出力経路と、ログ定義書の再現性を検証する。"""

import ast

from tsugite_logging.schema import ServerLogRecord, field_definitions

from tests.architecture.core.project import ROOT

LIBRARY = ROOT / "packages/logging/src/tsugite_logging"


def direct_outputs(path, source):
    tree = ast.parse(source)
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            module = (node.module or "") + "." if isinstance(node, ast.ImportFrom) else ""
            for alias in node.names:
                aliases[alias.asname or alias.name] = module + alias.name
    allowed = set()
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        if (path, node.name) == (LIBRARY / "__init__.py", "write_event"):
            expected = {
                "print(encode(enrich(record, trace_id=trace_id, exception=exception), ServerLogRecord), file=sys.stderr if stderr else None)"
            }
        elif (path, node.name) == (LIBRARY / "record.py", "write_browser_event"):
            expected = {
                "getattr(window, 'console', None)",
                "console is not None",
                "console.warn if record['level'] == 'WARN' else console.error",
                "sink(encode(record, LogRecord))",
            }
        else:
            continue
        for item in ast.walk(node):
            if isinstance(item, (ast.Call, ast.Compare, ast.IfExp)) and ast.unparse(item) in expected:
                allowed.update(ast.walk(item))

    for node in ast.walk(tree):
        if node in allowed:
            continue
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            name = aliases.get(node.id, node.id)
        elif isinstance(node, ast.Attribute):
            base, _, rest = ast.unparse(node).partition(".")
            name = aliases.get(base, base) + "." + rest
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "getattr"
            and len(node.args) >= 2
            and isinstance(node.args[1], ast.Constant)
        ):
            name = str(node.args[1].value)
        else:
            continue
        if (
            name
            in {
                "print",
                "builtins.print",
                "stdout",
                "stderr",
                "console",
                "os.write",
                "os.fdopen",
                "warnings.warn",
                "traceback.print_exc",
                "traceback.print_exception",
            }
            or (name == "sink" and path == LIBRARY / "record.py")
            or name.endswith((".stdout", ".stderr", ".console", ".__stdout__", ".__stderr__"))
            or (name.startswith("logging.") and path != LIBRARY / "__init__.py")
            or "logger" in name.split(".")[:-1]
            and name.rsplit(".", 1)[-1]
            in {"log", "debug", "info", "warning", "warn", "error", "exception", "critical"}
        ):
            yield node.lineno, name


def test_application_logs_use_contract():
    """全配布アプリで標準出力・ロガー・コンソールへの直接書き込みを検出する。"""
    sources = [*sorted((ROOT / "packages").glob("*/src")), ROOT / "packages/database/migrations"]
    failures = [
        (path, *entry)
        for source in sources
        for path in sorted(source.rglob("*.py"))
        for entry in direct_outputs(path, path.read_text())
    ]
    assert not failures, failures


def test_output_aliases_are_checked():
    """取り込み時や代入時に別名を付けても、独自のログ出力を検出する。"""
    examples = (
        "from builtins import print as send\nsend('text')",
        "import logging as log\nlog.getLogger().error('text')",
        "from sys import stderr as stream\nstream.write('text')",
        "import os as system\nsystem.write(2, b'text')",
        "send = window.console.error\nsend('text')",
        "send = getattr(window, 'console').log\nsend('text')",
        "from app import logger\nlogger.warning('text')",
    )
    for source in examples:
        assert list(direct_outputs(ROOT / "example.py", source)), source


def test_log_document_matches_contract():
    """項目・和名・説明・全列挙値を型から生成し、保存した定義書との差分を検出する。"""
    from packages.tools.design.generate import SIGNATURE, log_format

    generated = "\n".join([SIGNATURE, "", *log_format(), ""])
    assert generated == (ROOT / "docs/generated/logging.md").read_text()
    for name, (_, label, description) in field_definitions(ServerLogRecord).items():
        assert label and description and f"|`{name}`|" in generated.replace(" ", "")
