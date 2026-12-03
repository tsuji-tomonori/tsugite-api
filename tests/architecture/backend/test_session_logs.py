"""全てのAPIが公開するパス・クエリの項目と、ログへの出力方針を照合する。"""

from app.main import create_app
from sample_api.main import PRODUCTS
from tsugite_logging import REVIEWED


def test_parameters_have_logging_policy(monkeypatch):
    """デモを含む全操作で、公開するパス・クエリの各項目に記録またはマスクの方針がある。"""
    monkeypatch.setenv("TSUGITE_DEMO", "1")
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    for product, app in {"portal": create_app(), **PRODUCTS}.items():
        for path, operations in app.openapi()["paths"].items():
            for method, operation in operations.items():
                names = {
                    p["name"] for p in operation.get("parameters", ()) if p["in"] in {"path", "query"}
                }
                assert names <= REVIEWED, (product, path, method, names - REVIEWED)
                assert not names.intersection({"username", "password", "token", "client_secret"}), (
                    product,
                    path,
                )


def test_backend_logs_use_structured_emitters():
    """各配布単位の新しいログ出力が、機微情報の処理と実行コンテキストの付与を経由する。"""
    import ast

    from tests.architecture.core.project import ROOT

    sinks = {"app/core/diagnostics.py": {"logger.log"}, "tsugite_logging/__init__.py": {"print"}}
    for package in ("logging", "backend", "agent", "api-auth", "model", "sample_api", "database"):
        source = ROOT / "packages" / package / "src"
        for path in source.rglob("*.py"):
            allowed = sinks.get(path.relative_to(source).as_posix(), set())
            for node in ast.walk(ast.parse(path.read_bytes())):
                if isinstance(node, ast.Call):
                    call = ast.unparse(node.func)
                    if call == "print" or call.startswith(
                        ("logger.", "logging.", "sys.stdout.", "sys.stderr.")
                    ):
                        if call.rsplit(".", 1)[-1] in {
                            "log",
                            "debug",
                            "info",
                            "warn",
                            "warning",
                            "error",
                            "exception",
                            "critical",
                            "write",
                            "print",
                        }:
                            assert call in allowed, (path, node.lineno)
