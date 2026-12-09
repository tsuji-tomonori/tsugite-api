"""標準構成と接続先変更が日本語の全体図に反映されることを確認する。"""

from xml.etree import ElementTree

import pytest
from aws_cdk import App
from aws_cdk.assertions import Template

from packages.infra.src.stack import CatalogStack

# CDKの配布物を用意するpytestフィクスチャとして登録する。
from packages.infra.tests.conftest import cdk_test_assets  # noqa: F401
from packages.tools.design.architecture_overview import render
from packages.tools.design.infrastructure import settings


@pytest.mark.usefixtures("cdk_test_assets")
def test_overview_tracks_deployed_routes_and_models(tmp_path):
    """標準構成の接続を描き、認可経路の変更と生成モデルの切り離しを反映する。"""
    stack = CatalogStack(App(outdir=str(tmp_path / "out")), "TsugiteApi")
    resources = Template.from_stack(stack).to_json()["Resources"]
    diagram = render(resources, settings)
    assert ElementTree.fromstring(diagram).tag.endswith("}svg")
    for text in (
        "Amazon CloudFront",
        "呼び出し認可",
        "/api/invoke/{proxy+}",
        "HTTPS 3件",
        "回答生成",
        "非同期実行",
        "多要素認証が必須",
    ):
        assert text in diagram
    for resource in resources.values():
        props = resource.get("Properties", {})
        if props.get("AuthorizerId"):
            props["RouteKey"] = "ANY /changed/{proxy+}"
        props.get("Environment", {}).get("Variables", {}).pop("CHAT_GENERATE", None)
    updated = render(resources, settings)
    assert "/changed/{proxy+}" in updated
    assert "/api/invoke/{proxy+}" not in updated
    assert "回答生成" not in updated and "ツール選択" in updated
