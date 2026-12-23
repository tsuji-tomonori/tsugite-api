"""標準構成のリソース型と論理ID、スタック出力をスナップショットと照合する。"""

import csv
import json
from collections import Counter
from pathlib import Path

import pytest
from aws_cdk import App, AssetStaging, Environment
from aws_cdk.assertions import Match, Template

from packages.infra.src import stack
from packages.infra.src.stack import CatalogStack
from packages.tools.ci.audit_infra import synthesize_report

HERE = Path(__file__).resolve().parent


@pytest.fixture
def catalog_stack(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    return CatalogStack(
        App(outdir=str(tmp_path / "out")),
        "TsugiteApi",
        env=Environment(account="111111111111", region="ap-northeast-1"),
        analytics_reporting=False,
    )


def test_every_resource_has_description(catalog_stack):
    """各リソース型の全件に空白以外の用途が合成されることをCDKで検査する。"""
    template = Template.from_stack(catalog_stack)
    kinds = {resource["Type"] for resource in template.to_json()["Resources"].values()}
    assert kinds
    for kind in kinds:
        template.all_resources(
            kind, {"Metadata": {"Tsugite": {"Description": Match.string_like_regexp(r"\S")}}}
        )


def test_cloudformation_structure_matches_snapshot(catalog_stack):
    """標準構成のリソース型と論理ID、スタック出力をスナップショットと照合する。"""
    template = Template.from_stack(catalog_stack).to_json()
    actual = {
        "Resources": {
            key: resource["Type"]
            for key, resource in template["Resources"].items()
            if resource["Metadata"]["Tsugite"]["Component"] != "Chat"
        },
        "ChatResources": dict(
            Counter(
                resource["Type"]
                for resource in template["Resources"].values()
                if resource["Metadata"]["Tsugite"]["Component"] == "Chat"
            )
        ),
        "Outputs": template["Outputs"],
    }
    expected = json.loads((HERE / "cloudformation_snapshot.json").read_text(encoding="utf-8"))
    assert actual == expected


def test_cdk_nag_detects_no_new_findings(tmp_path):
    """AWS Solutionsの全ルールを実行し、記録済み以外の指摘がないことを確認する。"""
    report = synthesize_report(tmp_path / "out")
    with report.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert rows and any(row["Compliance"] == "Compliant" for row in rows)
    findings = Counter(
        f"{row['Rule ID']} {row['Resource ID']}" for row in rows if row["Compliance"] == "Non-Compliant"
    )
    known = json.loads((HERE / "cdk_nag_baseline.json").read_text(encoding="utf-8"))
    unexpected = findings - Counter(known)
    assert not unexpected, "CDK Nagの新規指摘\n" + "\n".join(
        f"{finding} × {count}" for finding, count in sorted(unexpected.items())
    )


def test_backend_layer_changes_only_with_dependencies(tmp_path):
    """ロジック変更で関数だけが更新され、依存変更で共有Layerだけが更新される。"""

    def synth(name):
        AssetStaging.clear_asset_hash_cache()
        app = App(outdir=str(tmp_path / name))
        resources = Template.from_stack(CatalogStack(app, "TsugiteApi")).to_json()["Resources"]
        handlers = {
            "app.main.handler",
            "api_auth.authorizer.handler",
            "app.migrate.handler",
            "app.core.chat_jobs.handler",
        }
        functions = {
            props["Handler"]: props
            for resource in resources.values()
            if resource["Type"] == "AWS::Lambda::Function"
            and (props := resource["Properties"]).get("Handler") in handlers
        }
        assert functions.keys() == handlers
        assert all(props["Runtime"] == "python3.15" for props in functions.values())
        layer_id = functions["app.main.handler"]["Layers"][0]["Ref"]
        refs = functions["app.main.handler"]["Layers"]
        assert len(refs) == 2 and refs[0] != refs[1]
        assert all(props["Layers"] == refs for props in functions.values())
        layer = resources[layer_id]
        assert layer["Type"] == "AWS::Lambda::LayerVersion"
        assert layer["Properties"]["CompatibleRuntimes"] == ["python3.15"]
        return layer, functions["app.main.handler"]["Code"]

    baseline_layer, baseline_code = synth("baseline")
    code = stack.ROOT / "build/backend/handler.py"
    code.write_text("print('logic update')\n", encoding="utf-8")
    layer, updated_code = synth("code-update")
    assert layer == baseline_layer
    assert updated_code != baseline_code
    (stack.ROOT / "build/runtime-layer.zip").write_bytes(b"updated dependencies")
    updated_layer, code = synth("dependency-update")
    assert updated_layer["Properties"]["Content"] != baseline_layer["Properties"]["Content"]
    assert code == updated_code


def test_model_layer_changes_are_isolated(tmp_path):
    """関数コード、判定用の依存、重みを個別に更新し、他の配布物が変化しないことを確認する。"""

    def synth(name):
        AssetStaging.clear_asset_hash_cache()
        app = App(outdir=str(tmp_path / name))
        resources = Template.from_stack(CatalogStack(app, "TsugiteApi")).to_json()["Resources"]
        codes = {}
        layers = {}
        for resource in resources.values():
            if resource["Type"] != "AWS::Lambda::Function":
                continue
            props = resource["Properties"]
            role = props.get("Environment", {}).get("Variables", {}).get("MODEL_ROLE")
            if role:
                expected_runtime = "python3.14" if role == "decision" else "python3.15"
                refs = props["Layers"]
                assert len(refs) == (3 if role == "decision" else 2)
                assert ("MODEL_BUCKET" in props["Environment"]["Variables"]) == (role != "decision")
                codes[role] = props["Code"]
                layers[role] = []
                for ref in refs[:-1]:
                    layer = resources[ref["Ref"]]
                    assert layer["Type"] == "AWS::Lambda::LayerVersion"
                    assert (
                        layer["Properties"]["CompatibleRuntimes"]
                        == [props["Runtime"]]
                        == [expected_runtime]
                    )
                    layers[role].append(layer["Properties"]["Content"])
        assert set(layers) == {"decision", "tool", "generate"}
        assert layers["tool"] == layers["generate"] != layers["decision"]
        return codes, layers

    codes, layers = synth("baseline")
    (stack.ROOT / "build/chat-decision/decision.py").write_text("# update\n", encoding="utf-8")
    new_codes, new_layers = synth("code")
    assert new_layers == layers
    assert new_codes["decision"] != codes["decision"]
    assert new_codes["tool"] == codes["tool"] and new_codes["generate"] == codes["generate"]
    (stack.ROOT / "build/decision-model-layer.zip").write_bytes(b"new model dependencies")
    final_codes, final_layers = synth("dependency")
    assert final_codes == new_codes
    assert final_layers["decision"][0] != layers["decision"][0]
    assert final_layers["decision"][1] == layers["decision"][1]
    assert final_layers["tool"] == layers["tool"]
    (stack.ROOT / "build/decision-weights-layer.zip").write_bytes(b"new weights")
    weight_codes, weight_layers = synth("weights")
    assert weight_codes == final_codes
    assert weight_layers["decision"][0] == final_layers["decision"][0]
    assert weight_layers["decision"][1] != final_layers["decision"][1]
    assert weight_layers["tool"] == final_layers["tool"]


def test_sample_functions_use_python_315(catalog_stack):
    """3環境のサンプルAPIがすべてPython 3.15で動作する構成になっている。"""
    Template.from_stack(catalog_stack).resource_properties_count_is(
        "AWS::Lambda::Function", {"Handler": "sample_api.main.handler", "Runtime": "python3.15"}, 3
    )


def test_schema_waits_for_chat_models(catalog_stack):
    """判定・ツール選択・生成の各関数の配備が完了してからDB移行を開始する。"""
    template = Template.from_stack(catalog_stack)
    functions = template.find_resources("AWS::Lambda::Function")
    model_ids = {
        logical_id
        for logical_id, function in functions.items()
        if "MODEL_ROLE" in function["Properties"].get("Environment", {}).get("Variables", {})
    }
    assert len(model_ids) == 3
    schema = template.to_json()["Resources"]["Schema"]
    assert model_ids.issubset(schema.get("DependsOn", []))


def test_gateway_http_integrations_use_fastapi(catalog_stack):
    """API Gatewayの全HTTP統合先がFastAPIを配備したLambdaであることを確認する。"""
    template = Template.from_stack(catalog_stack)
    functions = template.find_resources("AWS::Lambda::Function")
    integrations = template.find_resources("AWS::ApiGatewayV2::Integration")
    assert integrations
    for integration in integrations.values():
        props = integration["Properties"]
        assert props["IntegrationType"] == "AWS_PROXY"
        alias = template.find_resources("AWS::Lambda::Alias")[props["IntegrationUri"]["Ref"]]
        assert alias["Properties"]["Name"] == "live"
        function = alias["Properties"]["FunctionName"]["Ref"]
        assert functions[function]["Properties"]["Handler"] in {
            "app.main.handler",
            "sample_api.main.handler",
        }


def test_sample_gateway_bindings(catalog_stack):
    """ポータルと提供元のAPI IDが異なり、3環境の登録先・IAMルート・Lambdaが対応する。"""
    template = Template.from_stack(catalog_stack).to_json()
    resources = template["Resources"]
    outputs = template["Outputs"]
    sample_id = outputs["PublicSampleUrl"]["Value"]["Fn::GetAtt"][0]
    portal_id = outputs["GatewayEndpoint"]["Value"]["Fn::GetAtt"][0]
    gateways = {k for k, v in resources.items() if v["Type"] == "AWS::ApiGatewayV2::Api"}
    assert gateways == {sample_id, portal_id} and sample_id != portal_id
    routes = {
        r["Properties"]["RouteKey"]: r["Properties"]
        for r in resources.values()
        if r["Type"] == "AWS::ApiGatewayV2::Route" and r["Properties"]["ApiId"] == {"Ref": sample_id}
    }
    config = next(
        r["Properties"]["Value"] for r in resources.values() if r["Type"] == "AWS::SSM::Parameter"
    )

    def resolve(part):
        if isinstance(part, str):
            return part
        return (
            "https://sample.example" if part == {"Fn::GetAtt": [sample_id, "ApiEndpoint"]} else "other"
        )

    targets = json.loads("".join(resolve(part) for part in config["Fn::Join"][1]))["targets"]
    policies = [
        statement["Resource"]
        for resource in resources.values()
        if resource["Type"] == "AWS::IAM::Policy"
        for statement in resource["Properties"]["PolicyDocument"]["Statement"]
        if statement.get("Action") == "execute-api:Invoke"
    ]
    assert len(policies) == 1
    assert policies[0]["Fn::Join"][1][-2:] == [{"Ref": sample_id}, "/$default/*/*"]
    assert len(routes) == 6
    for env in ("sandbox", "staging", "production"):
        assert targets["stock-" + env] == {
            "kind": "https",
            "address": "https://sample.example/" + env,
            "owner": "supply",
            "environment": env,
            "sign_gateway": True,
        }
        for suffix in ("", "/{proxy+}"):
            route = routes["ANY /" + env + suffix]
            assert route["AuthorizationType"] == "AWS_IAM"
            integration = resources[route["Target"]["Fn::Join"][1][1]["Ref"]]["Properties"]
            alias = resources[integration["IntegrationUri"]["Ref"]]
            assert alias["Type"] == "AWS::Lambda::Alias"
            assert alias["Properties"]["Name"] == "live"
            function = resources[alias["Properties"]["FunctionName"]["Ref"]]["Properties"]
            assert function["Handler"] == "sample_api.main.handler"
            assert function["Environment"]["Variables"]["SAMPLE_GATEWAY_PREFIX"] == "/" + env


def test_published_versions_follow_only_their_function_inputs(tmp_path, monkeypatch, request):
    """コミットだけの変更、単独の関数変更、共有Layer変更で発行対象と切り戻し先を照合する。"""

    def synth(commit, name):
        monkeypatch.setenv("GITHUB_SHA", commit)
        AssetStaging.clear_asset_hash_cache()
        app = App(outdir=str(tmp_path / name))
        template = Template.from_stack(CatalogStack(app, "TsugiteApi")).to_json()
        resources = template["Resources"]
        records = {}
        for alias in resources.values():
            if alias["Type"] != "AWS::Lambda::Alias":
                continue
            props = alias["Properties"]
            assert props["Name"] == "live"
            assert not any(name.startswith("LiveVersion") for name in template["Parameters"])
            version_id, attribute = props["FunctionVersion"]["Fn::GetAtt"]
            version = resources[version_id]
            assert attribute == "Version"
            assert version["Properties"]["FunctionName"] == props["FunctionName"]
            assert version["DeletionPolicy"] == version["UpdateReplacePolicy"] == "Retain"
            stamp = version["Properties"]["Description"]["Ref"]
            assert stamp == version_id + "Commit" and template["Parameters"][stamp]["Default"] == commit
            records[
                resources[props["FunctionName"]["Ref"]]["Metadata"]["Tsugite"]["Name"].split("-")[-1]
            ] = version_id
        return records

    baseline = synth("a" * 40, "initial")
    assert set(baseline) == {
        "Api",
        "Access",
        "Migration",
        "Worker",
        "Decision",
        "Tool",
        "Generate",
        "Sample",
        "StagingSample",
        "ProductionSample",
    }
    assert synth("b" * 40, "unrelated") == baseline
    (stack.ROOT / "build/backend/handler.py").write_text("changed")
    changed = synth("c" * 40, "backend")
    assert {key for key in changed if baseline[key] != changed[key]} == {"Api"}
    (stack.ROOT / "build/runtime-layer.zip").write_bytes(b"changed")
    layered = synth("d" * 40, "layer")
    assert {key for key in layered if layered[key] != changed[key]} == {
        "Api",
        "Worker",
        "Migration",
        "Access",
    }
    (stack.ROOT / "build/logging-layer.zip").write_bytes(b"updated logging")
    logging_update = synth("e" * 40, "logging")
    assert all(logging_update[key] != version for key, version in layered.items())
    request.node.user_properties.append(
        ("measurement", "全10関数。コード単独で1件、実行依存で4件、共通ログLayerで10件を更新")
    )


def test_rollback_alias_selects_one_published_version(tmp_path):
    """指定した公開版だけを固定し、移行用・未知の関数・複数指定・不正な番号を拒否する。"""
    path = stack.ROOT / "deploy/rollback.json"
    for index, invalid in enumerate(
        ({"migration": 1}, {"unknown": 1}, {"backend": True}, {"tool": 0}, {"tool": 1, "decision": 1})
    ):
        path.write_text(json.dumps(invalid))
        with pytest.raises(ValueError, match="切り戻し"):
            CatalogStack(App(outdir=str(tmp_path / f"invalid-{index}")), "TsugiteApi")
    path.write_text('{"backend": 2}')
    template = Template.from_stack(CatalogStack(App(outdir=str(tmp_path / "pin")), "TsugiteApi"))
    aliases = template.find_resources("AWS::Lambda::Alias")
    pinned = [
        r["Properties"] for r in aliases.values() if isinstance(r["Properties"]["FunctionVersion"], str)
    ]
    assert len(aliases) == 10 and len(pinned) == 1
    assert pinned[0]["FunctionVersion"] == "2"
    assert (
        template.to_json()["Resources"][pinned[0]["FunctionName"]["Ref"]]["Properties"]["Handler"]
        == "app.main.handler"
    )


def test_published_log_inventory(catalog_stack):
    """標準構成の全LambdaとAPIからログ一覧を再生成し、掲載版との相違を検出する。"""
    from packages.tools.design.log_inventory import OUTPUT, document

    resources = Template.from_stack(catalog_stack).to_json()["Resources"]
    assert document(resources) == OUTPUT.read_text(encoding="utf-8")
