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
