"""共通ログの配布元と利用側の依存宣言を検証する。"""

import ast
import sys
import tomllib

from tests.architecture.core.project import ROOT


def test_logging_library_is_standalone():
    """共通ログのwheelがバックエンドを含む他の配布単位に依存せずに使える。"""
    package = ROOT / "packages/logging"
    metadata = tomllib.loads((package / "pyproject.toml").read_text())["project"]
    assert metadata["name"] == "tsugite-logging" and metadata["dependencies"] == []
    for module in (package / "src/tsugite_logging").glob("*.py"):
        for node in ast.walk(ast.parse(module.read_bytes())):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                continue
            assert all(
                name.partition(".")[0] in sys.stdlib_module_names | {"tsugite_logging"} for name in names
            ), module
