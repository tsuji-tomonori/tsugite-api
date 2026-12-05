"""合成したスタックとAWS公式の表から、配備先で考慮するサービスクォータを生成する。"""

import argparse
import json
import os
import re
import subprocess
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

from .quota_catalog import PAGES

TEMPLATE = Path("packages/infra/cdk.out/TsugiteApi.template.json")
OUTPUT = Path("docs/generated/infra/quotas.md")
DOCS = "https://docs.aws.amazon.com/"
VALUE_COLUMNS = ("Default", "Default quota", "Default limit", "Value")
ADJUST_COLUMNS = ("Adjustable", "Can be increased", "Configurable?")
IAM_SERVICES = {
    "cognito-idp": "Cognito",
    "execute-api": "ApiGatewayV2",
    "firehose": "KinesisFirehose",
    "kms": "KMS",
}


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self.row: list[str] = []
        self.cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in {"th", "td"}:
            self.cell = []
        elif self.cell is not None and tag in {"br", "p", "li"}:
            self.cell.append(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in {"th", "td"} and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr":
            self.rows.append(self.row)


def services(resources):
    used = defaultdict(set)
    used["CloudFormation"].add(f"スタック全体（{len(resources)}リソース）")
    for resource in resources.values():
        kind = resource["Type"]
        if kind.startswith("AWS::") and kind != "AWS::CDK::Metadata":
            used[kind.split("::")[1]].add(kind)
        if kind.startswith("AWS::IAM::"):
            properties = resource["Properties"]
            policies = [properties, *properties.get("Policies", [])]
            for policy in policies:
                for statement in policy.get("PolicyDocument", {}).get("Statement", []):
                    if statement.get("Effect") != "Allow":
                        continue
                    actions = statement.get("Action", [])
                    for action in [actions] if isinstance(actions, str) else actions:
                        prefix = action.split(":")[0]
                        name = IAM_SERVICES.get(prefix, prefix)
                        service = next((s for s, _, _ in PAGES if s.lower() == name.lower()), name)
                        used[service].add(f"IAM操作（{prefix}）")
    unknown = sorted(used.keys() - {service for service, _, _ in PAGES})
    if unknown:
        raise ValueError(f"公式Quotaの照合対象が未定義です: {', '.join(unknown)}")
    return used


def regional(value, region):
    pattern = r"([a-z]{2}(?:-[a-z0-9]+)+-\d+|Each of the other supported Regions):\s*"
    parts = re.split(pattern, value)
    if len(parts) == 1:
        return value
    limits = dict(zip(parts[1::2], (part.strip() for part in parts[2::2]), strict=True))
    result = limits.get(region) or limits.get("Each of the other supported Regions")
    if not result:
        raise ValueError(f"{region} の既定値がありません: {value}")
    return result


def quota_rows(html, names, region, url):
    parser = Tables()
    parser.feed(html)
    headers: list[str] = []
    found = {}
    for row in parser.rows:
        if any(column in row for column in VALUE_COLUMNS):
            headers = row
        elif row and row[0] in names:
            record = dict(zip(headers, row, strict=True))
            value = next((record[key] for key in VALUE_COLUMNS if key in record), "")
            if not value or row[0] in found:
                raise ValueError(f"既定値を一意に特定できません: {row[0]} {url}")
            adjustable = next((record[key] for key in ADJUST_COLUMNS if key in record), "公式表に欄なし")
            found[row[0]] = (
                regional(value, region),
                {"Yes": "可", "No": "不可"}.get(adjustable, adjustable),
            )
    missing = sorted(names.keys() - found.keys())
    if missing:
        raise ValueError(f"公式表に該当行がありません: {', '.join(missing)} {url}")
    return found


def download(url):
    return subprocess.run(
        [
            "curl",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--retry",
            "2",
            "--max-time",
            "30",
            url,
        ],
        check=True,
        stdout=subprocess.PIPE,
        encoding="utf-8",
    ).stdout


def document(resources, region, fetch=download):
    used = services(resources)
    lines = [
        "<!-- task docs:quotas で生成 -->",
        "",
        "# AWSサービスのクォータ",
        "",
        f"対象リージョンは `{region}`。値はAWS公式ドキュメントの既定値です。"
        "アカウントに適用された個別の緩和値や現在の使用量は含みません。",
        "",
        "合成済みCloudFormationのリソースとIAMポリシーの許可操作を対象とします。"
        "カスタムリソースもスタックのリソース数に含みます。",
        "",
    ]
    for service in sorted(used):
        lines.extend(
            [
                f"## {service}",
                "",
                "構成上の根拠　" + "、".join(sorted(used[service])),
                "",
                "| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |",
                "| --- | --- | --- | --- |",
            ]
        )
        for name, path, entries in PAGES:
            if name != service:
                continue
            url = DOCS + path
            rows = quota_rows(fetch(url), entries, region, url)
            for key, reason in entries.items():
                value, adjustable = rows[key]
                value = value.replace("|", r"\|")
                lines.append(f"| {reason} | [{key}]({url}) | {value} | {adjustable} |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, default=TEMPLATE)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    parser.add_argument("--region", default=os.getenv("AWS_REGION") or "ap-northeast-1")
    args = parser.parse_args()
    resources = json.loads(args.template.read_text(encoding="utf-8"))["Resources"]
    page = document(resources, args.region)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
