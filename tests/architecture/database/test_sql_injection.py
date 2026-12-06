"""実行時のSQLに値や識別子を文字列として埋め込む変更を検出する。"""

import ast
import subprocess

from ..core.project import ROOT, project_files


def sql_roots():
    return [*sorted((ROOT / "packages").glob("*/src")), ROOT / "packages/database/migrations"]


def test_sql_strings_are_parameterized():
    """各パッケージの配布コードとDB移行にSQL文字列を組み立てる変更があれば失敗する。"""
    result = subprocess.run(
        ["ruff", "check", "--isolated", "--select", "S608", *sql_roots()],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def dynamic_sql_lines(path, source):
    module = ast.parse(source)
    aliases = {}
    for node in ast.walk(module):
        if isinstance(node, ast.Import):
            for name in node.names:
                if name.asname:
                    aliases[name.asname] = name.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            for name in node.names:
                aliases[name.asname or name.name] = f"{node.module}.{name.name}"

    lines = []
    for call in (node for node in ast.walk(module) if isinstance(node, ast.Call)):
        name = ast.unparse(call.func)
        root, dot, rest = name.partition(".")
        qualified = aliases.get(root, root) + dot + rest
        method = name.rsplit(".", 1)[-1]
        if qualified.startswith("sqlalchemy.") and qualified.rsplit(".", 1)[-1] in {
            "text",
            "TextClause",
            "literal_column",
        }:
            index, keys = 0, {"text"}
        elif method == "exec_driver_sql" and path not in {
            "packages/backend/src/app/migrate.py",
            "packages/database/src/tsugite_db/migration_indexes.py",
        }:
            index, keys = 0, {"statement"}
        elif dot and path.startswith("packages/sample_api/src/") and method in {"one", "all"}:
            index, keys = 1, {"query"}
        elif (
            path.startswith("packages/sample_api/src/")
            and path != "packages/sample_api/src/sample_api/core/database.py"
            and method in {"execute", "executemany", "executescript"}
        ):
            index, keys = 0, {"sql", "sql_script"}
        else:
            continue
        expr = next((kw.value for kw in call.keywords if kw.arg in keys), None)
        if expr is None and len(call.args) > index:
            expr = call.args[index]
        if not isinstance(expr, ast.Constant) or not isinstance(expr.value, str):
            lines.append(call.lineno)
    return lines


def test_raw_sql_uses_fixed_templates():
    """生SQLの入口とサンプル商品の問い合わせには固定のSQL文を渡す。"""
    failures = []
    for root in sql_roots():
        for file in project_files(root, ".py"):
            path = file.relative_to(ROOT).as_posix()
            for line in dynamic_sql_lines(path, file.read_text(encoding="utf-8")):
                failures.append(f"{path}:{line}")
    assert not failures, "\n".join(failures)
