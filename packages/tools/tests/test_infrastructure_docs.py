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
            "Metadata": {"Tsugite": {"Component": "Bindings"}},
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
                "Tsugite": {"Component": "Portal", "Name": "配備ヘルパー"},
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
    assert "| `Value.targets[0].arn` | `${GetAtt:Fn.Arn}` |" in sheet
    assert "| `Unknown.Fn::If[1]` | `${Ref:Target}` |" in sheet
    assert "| `Text.enabled` | `false` |" in sheet
    assert "| `Text.empty` | `（空の配列）` |" in sheet
    assert "| `Text.prefix` | <code>a&#124;b</code> |" in sheet
    assert "| `DeletionPolicy` | `Retain` |" in sheet
    portal = (out / "component-Portal.md").read_text(encoding="utf-8")
    assert "配備ヘルパー" in portal and "内部パス" not in portal
    assert "Tags[" not in sheet and "Metadata" not in sheet
    tag_table = sheet.split("## タグ")[1].split("## 設定値")[0]
    assert (
        "| リソース名 | `Name` |" in tag_table and "](#r-originalid) | `設定パラメーター` |" in tag_table
    )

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


def test_schema_translation_delta(tmp_path):
    """ネストした定義と制約を掲載し、同じ英文を一度だけ翻訳して説明の変更分を更新する。"""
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
        "Metadata": {"Tsugite": {"Component": "Runtime"}},
        "Properties": {"Tags": {"Name": "実行設定"}, "Rules": [{"Mode": "ON", "Size": 4}, {"Size": 5}]},
    }
    template = tmp_path / "template.json"
    resource["DependsOn"] = "Other"
    other = {
        "Type": "Custom::Helper",
        "Metadata": {"Tsugite": {"Name": "ヘルパー", "Component": "Runtime"}},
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
    reference = (out / "parameters.md").read_text()
    assert "Rules[].Mode" in reference and "候補 ON / OFF" in reference
    assert "訳 The size." in reference and "最小 0、最大 8" in reference
    sheet = (out / "component-Runtime.md").read_text()
    assert "`DependsOn` | `ヘルパー`" in sheet and "CDK" not in sheet
    assert "Rules[1].Size" in sheet
    timestamps = {f: f.stat().st_mtime_ns for f in out.iterdir()}
    render()
    assert calls == [["The mode.", "The size."]]
    assert timestamps == {f: f.stat().st_mtime_ns for f in out.iterdir()}
    schema["definitions"]["Rule"]["properties"]["Size"]["description"] = "New size."
    render()
    assert calls[-1] == ["New size."]
    assert "The size." not in (out / "translations.json").read_text()
    assert (out / "component-Runtime.md").stat().st_mtime_ns == timestamps[out / "component-Runtime.md"]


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
    assert infra_schema.definition(schema, "Properties.Mode")[2] == "文字列、候補 ON / OFF"
    assert "HTTP / AWS" in infra_schema.domain(
        {"description": "One of the following:\n`HTTP`: ...\n`AWS`: ..."}
    )
    assert "候補" not in infra_schema.domain(
        {"description": "Valid values are any string matching `ARN`."}
    )
    assert not infra_schema.matches(r"\p{L}", "A")
