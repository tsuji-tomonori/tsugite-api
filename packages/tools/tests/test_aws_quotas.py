"""公式表の変更、リージョン差、配備サービスの追加をQuota一覧で検出する。"""

import json
import sys
from html import escape
from unittest.mock import patch

import pytest

from packages.tools.design import aws_quotas as quotas


def table(headers, rows):
    return (
        "<table>"
        + "".join(
            "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
            for row in [headers, *rows]
        )
        + "</table>"
    )


def test_region_and_quota_drift():
    """地域別の値を対象地域とその他に分け、公式値の変更・行の欠落・重複を検出する。"""
    headers = ["Name", "Default", "Adjustable"]
    entries = {"Rate": "配信"}
    rates = "us-east-1: 5 ap-northeast-1: 3 Each of the other supported Regions: 1"
    row = ["Rate", rates, "Yes"]
    html = table(headers, [row]).replace(" ap-northeast", "<br/>ap-northeast")
    assert quotas.quota_rows(html, entries, "ap-northeast-1", "aws") == {"Rate": ("3", "可")}
    assert quotas.quota_rows(html, entries, "us-west-2", "aws") == {"Rate": ("1", "可")}
    assert quotas.quota_rows(html.replace(": 3", ": 9"), entries, "ap-northeast-1", "aws") == {
        "Rate": ("9", "可")
    }
    with pytest.raises(ValueError, match="該当行"):
        quotas.quota_rows(html, {"Other": ""}, "us-west-2", "aws")
    with pytest.raises(ValueError, match="一意"):
        quotas.quota_rows(table(headers, [row, row]), entries, "us-east-1", "aws")
    with pytest.raises(ValueError, match="既定値"):
        quotas.regional("ap-east-1: 10", "ap-south-1")


def test_stack_and_policy_select_sources(tmp_path, monkeypatch):
    """テンプレートと許可操作から必要な公式表だけを読み、取得失敗時には掲載版を維持する。"""
    resources = {
        "CDK": {"Type": "AWS::CDK::Metadata"},
        "Hook": {"Type": "Custom::Hook"},
        "Role": {
            "Type": "AWS::IAM::Role",
            "Properties": {
                "Policies": [
                    {
                        "PolicyDocument": {
                            "Statement": [
                                {"Effect": "Allow", "Action": ["kms:Decrypt"]},
                                {"Effect": "Deny", "Action": "unused:Delete"},
                            ]
                        }
                    }
                ]
            },
        },
    }
    sources = {}
    for service, path, entries in quotas.PAGES:
        if service in {"CloudFormation", "KMS", "IAM"}:
            if service == "CloudFormation":
                html = table(
                    ["Quotas", "Description", "Value"], [["Resources", "件数", "500 resources"]]
                )
            else:
                html = table(["Name", "Default", "Adjustable"], [[key, "7", "No"] for key in entries])
            sources[quotas.DOCS + path] = html
    page = quotas.document(resources, "ap-northeast-1", sources.__getitem__)
    assert "3リソース" in page and "500 resources | 公式表に欄なし" in page
    assert "## KMS" in page and "IAM操作（kms）" in page and "| 7 | 不可 |" in page
    assert "## Lambda" not in page
    with pytest.raises(ValueError, match="NewService"):
        quotas.services({"New": {"Type": "AWS::NewService::Resource"}})
    target, template = tmp_path / "quotas.md", tmp_path / "template.json"
    template.write_text(json.dumps({"Resources": resources}))
    monkeypatch.setattr(sys, "argv", ["quotas", "--template", str(template), "--out", str(target)])
    with patch.object(quotas, "document", return_value=page):
        quotas.main()
    with patch.object(quotas, "document", side_effect=RuntimeError("取得失敗")):
        with pytest.raises(RuntimeError, match="取得失敗"):
            quotas.main()
    assert target.read_text(encoding="utf-8") == page
