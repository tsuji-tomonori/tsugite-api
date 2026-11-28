"""操作別の未検証ステータスを検出する。"""

import json
import subprocess
from xml.etree import ElementTree

import pytest
import yaml
from sample_api.main import PRODUCTS

from packages.tools.testing import http_contracts
from packages.tools.testing.http_contracts import missing_responses


def test_missing_status_is_scoped_to_the_operation():
    """別の操作で同じ500を観測しても、未検証の操作とステータスを報告する。"""
    operations = {"get": {"responses": {"200": {}, "500": {}}}}
    document = {"paths": {"/a": operations, "/b": operations}}
    report = {
        "endpoints": [
            {"path": "/a", "methods": [{"method": "GET", "response_codes": {"200": 1, "500": 1}}]},
            {"path": "/b", "methods": [{"method": "GET", "response_codes": {"200": 1, "500": 0}}]},
        ]
    }
    assert missing_responses(document, report) == [("/b", "get", "500")]
    report["endpoints"][1]["methods"][0]["response_codes"]["500"] = 1
    assert missing_responses(document, report) == []


def test_contract_runner_measures_every_published_api(tmp_path, monkeypatch):
    """デモを含むバックエンド仕様を生成し、公開商品ごとにその仕様・テスト・URL接頭辞を対応させる。"""
    samples = http_contracts.SAMPLES.resolve()
    monkeypatch.setattr(http_contracts, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(http_contracts, "SAMPLES", samples)
    monkeypatch.delenv("TSUGITE_DEMO", raising=False)
    calls = []
    monkeypatch.setattr(http_contracts, "measure", lambda *args: calls.append(args))
    http_contracts.main()
    backend, target = calls.pop(0)
    paths = json.loads(backend.read_text())["paths"]
    assert "/api/health" in paths and "/api/demo/{persona}" in paths
    assert target == "packages/backend/tests"
    slugs = {path.stem for path in samples.glob("*.yaml")}
    assert slugs == set(PRODUCTS)
    assert sorted(calls) == sorted(
        (
            samples / f"{slug}.yaml",
            f"packages/sample_api/tests/test_http_contract.py::test_product_http_contract[{slug}]",
            f"--coverage-strip-prefix=/{slug}",
        )
        for slug in slugs
    )


def test_contract_measurement_uses_real_responses(tmp_path, monkeypatch):
    """商品テストのHTTP応答を実測し、仕様に未観測のステータスが増えたら操作と番号を報告する。"""
    slug = "warehouse-stock"
    spec = tmp_path / f"{slug}.yaml"
    spec.write_bytes((http_contracts.SAMPLES / spec.name).read_bytes())
    output = tmp_path / "reports"
    monkeypatch.setattr(http_contracts, "REPORTS", output)
    target = f"packages/sample_api/tests/test_http_contract.py::test_product_http_contract[{slug}]"
    option = f"--coverage-strip-prefix=/{slug}"
    http_contracts.measure(spec, target, option)
    report = json.loads((output / slug / "coverage.json").read_text())
    health = next(endpoint for endpoint in report["endpoints"] if endpoint["path"] == "/health")
    assert health["methods"][0]["response_codes"]["500"] > 0
    document = yaml.safe_load(spec.read_text())
    document["paths"]["/health"]["get"]["responses"]["503"] = {"description": "一時停止"}
    spec.write_text(yaml.safe_dump(document))
    with pytest.raises(SystemExit, match="warehouse-stock: GET /health → 503 未検証"):
        http_contracts.measure(spec, target, option)


def test_contract_measurement_propagates_a_failing_test(tmp_path, monkeypatch):
    """HTTP本文の契約違反でテストが失敗した場合、過去の計測レポートがあっても検証を失敗にする。"""
    spec = http_contracts.SAMPLES.resolve() / "warehouse-stock.yaml"
    output = tmp_path / "reports"
    monkeypatch.setattr(http_contracts, "REPORTS", output)
    previous = output / spec.stem / "coverage.json"
    previous.parent.mkdir(parents=True)
    previous.write_text('{"endpoints":[]}')
    target = tmp_path / "test_response.py"
    target.write_text(
        "import yaml\n"
        "from fastapi import FastAPI\n"
        "from fastapi.testclient import TestClient\n"
        "from pathlib import Path\n"
        "from tests.support.http_contract import Contract\n"
        "def test_body():\n"
        f"    spec = yaml.safe_load(Path({str(spec)!r}).read_text())\n"
        "    app = FastAPI()\n"
        "    app.get('/health')(lambda: {'status': []})\n"
        "    with TestClient(app) as client:\n"
        "        response = client.get('/health')\n"
        "    Contract(spec).check('/health', 'get', response)\n"
    )
    junit = tmp_path / "result.xml"
    with pytest.raises(subprocess.CalledProcessError) as failure:
        http_contracts.measure(spec, str(target), f"--junitxml={junit}")
    assert failure.value.returncode == 1
    error = ElementTree.parse(junit).find(".//failure")
    assert "Response violates schema" in error.text, error.get("message")


def test_contract_requires_public_operations():
    """パスの説明や共通パラメーターだけの仕様は、検査済みの操作がないため拒否する。"""
    document = {"paths": {"/items": {"parameters": [], "description": "在庫"}}}
    with pytest.raises(ValueError, match="検査対象の応答がありません"):
        missing_responses(document, {"endpoints": []})


def test_measurement_fails_if_the_current_report_is_absent(tmp_path, monkeypatch):
    """計測処理がレポートを書かなかった場合は、同じ仕様の過去の合格結果を採用しない。"""
    spec = tmp_path / "service.json"
    spec.write_text('{"paths":{"/items":{"get":{"responses":{"200":{}}}}}}')
    monkeypatch.setattr(http_contracts, "REPORTS", tmp_path)
    stale = tmp_path / "service" / "coverage.json"
    stale.parent.mkdir()
    stale.write_text(
        '{"endpoints":[{"path":"/items","methods":[{"method":"GET","response_codes":{"200":1}}]}]}'
    )
    monkeypatch.setattr(http_contracts.subprocess, "run", lambda *args, **kwargs: None)
    with pytest.raises(FileNotFoundError, match="coverage.json"):
        http_contracts.measure(spec, "test_service.py")
