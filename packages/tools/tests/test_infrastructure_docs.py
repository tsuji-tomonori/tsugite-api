"""各リソースを所属別に掲載し、配列・参照・埋め込みJSONを項目ごとの行に展開する。"""

import json

import pytest

from packages.tools.design import infra_schema
from packages.tools.design.infrastructure import generate


def test_component_parameter_sheet(tmp_path):
    """各リソースを所属別に掲載し、配列・参照・埋め込みJSONを項目ごとの行に展開する。"""
    template = tmp_path / "TsugiteApi.template.json"
    out = tmp_path / "docs"
    resources = {
        "OriginalId": {
            "Type": "AWS::SSM::Parameter",
            "Metadata": {
                "Tsugite": {"Component": "Bindings", "Description": "実行時の接続先を保管する。"}
            },
            "Properties": {
                "Tags": [{"Key": "Name", "Value": "設定パラメーター"}],
                "Value": {
                    "Fn::Join": ["", ['{"targets":[{"arn":"', {"Fn::GetAtt": ["Fn", "Arn"]}, '"}]}']]
                },
                "Text": '{"prefix":"a|b","enabled":false,"empty":[]}',
                "Unknown": {"Fn::If": ["HasTarget", {"Ref": "Target"}, "none"]},
            },
            "DeletionPolicy": "Retain",
        },
        "Helper": {
            "Type": "Custom::Helper",
            "Metadata": {
                "Tsugite": {
                    "Component": "Portal",
                    "Name": "配備ヘルパー",
                    "Description": "画面を配備する。",
                },
                "aws:cdk:path": "内部パス",
            },
        },
    }
    template.write_text(json.dumps({"Resources": resources}))
    generate(template, out, schemas={})
    index = (out / "README.md").read_text(encoding="utf-8")
    sheet = (out / "component-Bindings.md").read_text(encoding="utf-8")
    assert "2コンポーネント、2リソース" in index
    assert "[`設定パラメーター`](#r-originalid)" in sheet and "Custom::Helper" not in sheet
    assert "| `Value.targets[0].arn` | AWS公開仕様に説明なし | `${GetAtt:Fn.Arn}` |" in sheet
    assert "| `Unknown.Fn::If[1]` | AWS公開仕様に説明なし | `${Ref:Target}` |" in sheet
    assert "| `Text.enabled` | AWS公開仕様に説明なし | `false` |" in sheet
    assert "| `Text.empty` | AWS公開仕様に説明なし | `（空の配列）` |" in sheet
    assert "| `Text.prefix` | AWS公開仕様に説明なし | <code>a&#124;b</code> |" in sheet
    assert "| `DeletionPolicy` | スタック削除時の扱い | `Retain` |" in sheet
    portal = (out / "component-Portal.md").read_text(encoding="utf-8")
    assert "配備ヘルパー" in portal and "内部パス" not in portal
    assert "Tags[" not in sheet and "Metadata" not in sheet
    section = sheet.split("## `設定パラメーター`")[1]
    assert "リソースタイプ　`AWS::SSM::Parameter`" in section
    assert "用途　実行時の接続先を保管する。" in section
    settings_table, tag_table = section.split("### タグ")
    assert "| 設定項目 | 定義 | 設定値 |" in settings_table and "| `Name` |" not in settings_table
    assert "| `Name` | `設定パラメーター` |" in tag_table
    assert "| — | タグなし |" in portal and "| — | 設定項目なし | — |" in portal

    expected = {p.name: p.read_bytes() for p in out.iterdir()}
    generate(template, out, schemas={})
    assert expected == {p.name: p.read_bytes() for p in out.iterdir()}
    del resources["Helper"]
    template.write_text(json.dumps({"Resources": resources}))
    (out / "component-notes.md").write_text("# 作業メモ", encoding="utf-8")
    generate(template, out, schemas={})
    assert not (out / "component-Portal.md").exists()
    assert (out / "component-notes.md").exists()


def test_missing_component_identifies_resource(tmp_path):
    """所属が欠けたリソースは論理IDを示して生成を止める。"""
    template = tmp_path / "stack.template.json"
    template.write_text('{"Resources":{"Orphan":{"Type":"Custom::Helper"}}}')
    with pytest.raises(ValueError, match="Orphan"):
        generate(template, tmp_path / "docs", schemas={})


def test_missing_resource_description(tmp_path):
    """空白だけの用途は、該当するリソース名を示して設計書の生成を止める。"""
    template = tmp_path / "stack.template.json"
    resource = {
        "Type": "Custom::Thing",
        "Metadata": {"Tsugite": {"Component": "Portal", "Description": " "}},
    }
    template.write_text(json.dumps({"Resources": {"MissingPurpose": resource}}))
    with pytest.raises(ValueError, match=r"MissingPurpose: Metadata.Tsugite.Description"):
        generate(template, tmp_path / "docs", schemas={})


def test_schema_translation_delta(tmp_path):
    """ネストした定義と設定値を同じ行に掲載し、同じ英文を一度だけ翻訳して説明の変更分を更新する。"""
    schema = {
        "properties": {"Rules": {"type": "array", "items": {"$ref": "#/definitions/Rule"}}},
        "definitions": {
            "Rule": {
                "type": "object",
                "properties": {
                    "Mode": {"description": "The mode.", "enum": ["ON", "OFF"], "type": "string"},
                    "Size": {"description": "The size.", "minimum": 0, "maximum": 8, "type": "integer"},
                },
            }
        },
    }
    schemas = {"AWS::Example::Thing": schema}
    resource = {
        "Type": "AWS::Example::Thing",
        "Metadata": {"Tsugite": {"Component": "Runtime", "Description": "実行設定を読み込む。"}},
        "Properties": {"Tags": {"Name": "実行設定"}, "Rules": [{"Mode": "ON", "Size": 4}, {"Size": 5}]},
    }
    template = tmp_path / "template.json"
    resource["DependsOn"] = "Other"
    other = {
        "Type": "Custom::CDKBucketDeployment",
        "Properties": {"Prune": False},
        "Metadata": {
            "Tsugite": {
                "Name": "ヘルパー",
                "Component": "Runtime",
                "Description": "実行設定を読み込む。",
            }
        },
    }
    template.write_text(
        json.dumps(
            {"Resources": {"One": resource, "Other": other, "CDK": {"Type": "AWS::CDK::Metadata"}}}
        )
    )
    out = tmp_path / "docs"
    calls = []

    def translate(sentences):
        calls.append(sentences)
        return ["訳 " + s for s in sentences]

    def render():
        generate(template, out, schemas=schemas, translate=translate)

    render()
    assert not (out / "parameters.md").exists()
    sheet = (out / "component-Runtime.md").read_text(encoding="utf-8")
    assert (
        "| `Prune` | 配布物に含まれないファイルを同期時に配備先から削除するかどうか。 | `false` |"
        in sheet
    )
    first = sheet.split("## `実行設定`")[1].split("### タグ")[0]
    assert "| `Rules[0].Mode` | 訳 The mode. | `ON` |" in first
    assert "| `Rules[1].Size` | 訳 The size. | `5` |" in first
    assert "| `DependsOn` | 先に作成するリソース | `ヘルパー` |" in first
    assert (
        "型・許容値" not in sheet and "parameters.md" not in sheet and "AWS::CDK::Metadata" not in sheet
    )
    timestamps = {f: f.stat().st_mtime_ns for f in out.iterdir()}
    render()
    assert calls == [["The mode.", "The size."]]
    assert timestamps == {f: f.stat().st_mtime_ns for f in out.iterdir()}
    schema["definitions"]["Rule"]["properties"]["Size"]["description"] = "New size."
    render()
    assert calls[-1] == ["New size."]
    assert "The size." not in (out / "translations.json").read_text()
    assert "訳 New size." in (out / "component-Runtime.md").read_text(encoding="utf-8")


def test_region_schemas_and_verified_download(tmp_path, monkeypatch):
    """東京用の索引でスキーマを解決し、取得済みの配布物を検証して再利用する。"""
    import hashlib
    from zipfile import ZipFile

    wheel = tmp_path / "source.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("cfnlint/data/schemas/providers/ap-northeast-1.json", '{"AWS::A::B":"abc"}')
        archive.writestr("cfnlint/data/schemas/resources/abc.json", '{"typeName":"AWS::A::B"}')
    monkeypatch.setattr(infra_schema, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(infra_schema, "SCHEMA_SHA", hashlib.sha256(wheel.read_bytes()).hexdigest())
    monkeypatch.setattr(infra_schema, "SCHEMA_URL", wheel.as_uri())
    assert infra_schema.load_schemas("ap-northeast-1", ["AWS::A::B", "Custom::Thing"]) == {
        "AWS::A::B": {"typeName": "AWS::A::B"}
    }
    wheel.unlink()
    assert infra_schema.load_schemas("ap-northeast-1", ["AWS::A::B"])
    (infra_schema.CACHE / infra_schema.SCHEMA_SHA).write_bytes(b"wrong")
    with pytest.raises(ValueError, match="SHA-256"):
        infra_schema.load_schemas("ap-northeast-1", [])


def test_documentation_fills_missing_nested_descriptions(tmp_path, monkeypatch):
    """AWS CDKの同一リソースに属する説明だけを補い、明記された候補と制約を保つ。"""
    import gzip
    import io
    import tarfile

    dataset = {
        "resource": {
            "entities": [
                {
                    "$id": "r",
                    "cloudFormationType": "AWS::Test::Used",
                    "properties": {
                        "Mode": {"documentation": "The mode. Valid values are `ON` or `OFF`."}
                    },
                },
                {"$id": "s", "cloudFormationType": "AWS::Test::Unused"},
            ]
        },
        "typeDefinition": {
            "entities": [
                {"$id": "t", "name": "Detail", "properties": {"Count": {"documentation": "The count."}}}
            ]
        },
        "usesType": {"forward": {"r": [{"$id": "t"}]}},
    }
    archive = tmp_path / "spec.tgz"
    data = gzip.compress(json.dumps({"schema": dataset}).encode())
    with tarfile.open(archive, "w:gz") as package:
        info = tarfile.TarInfo("package/db.json.gz")
        info.size = len(data)
        package.addfile(info, io.BytesIO(data))
    monkeypatch.setattr(infra_schema, "verified_file", lambda url, sha: archive)
    nested = {"properties": {"Count": {"type": "integer", "maximum": 7}}}
    schema = {
        "properties": {"Mode": {"type": "string", "description": "The mode."}},
        "definitions": {"Detail": nested},
    }
    infra_schema.add_documentation({"AWS::Test::Used": schema})
    assert nested["properties"]["Count"] == {
        "description": "The count.",
        "maximum": 7,
        "type": "integer",
    }
    assert infra_schema.definition(schema, "Properties.Mode").startswith("The mode.")
    assert not infra_schema.matches(r"\p{L}", "A")
