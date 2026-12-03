"""認証コードと配信スタックから暗号技術台帳を生成する。"""

import ast
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from aws_cdk import App, Stack
from aws_cdk import aws_apigatewayv2 as gateway
from aws_cdk import aws_secretsmanager as sm
from aws_cdk.assertions import Template

from packages.infra.src.components import delivery

ROOT = Path(__file__).resolve().parents[3]
PAGE = Path("security/cryptography.md")
CATALOG = Path(__file__).with_suffix(".toml")


def authentication(root):
    facts: dict[str, list[str]] = {}
    for filename in ("core/auth", "core/access_token", "core/browser_session", "integrations/upstream"):
        path = root / f"packages/backend/src/app/{filename}.py"
        tree = ast.parse(path.read_bytes(), filename=str(path))
        for func in (node for node in tree.body if isinstance(node, ast.FunctionDef)):
            for call in (node for node in ast.walk(func) if isinstance(node, ast.Call)):
                name = ast.unparse(call.func)
                identifier = f"{filename}.{func.name}"
                if name in {"jwt.encode", "jwt.decode"}:
                    keyword = "algorithm" if name == "jwt.encode" else "algorithms"
                    value = next((k.value for k in call.keywords if k.arg == keyword), None)
                    algorithm = ast.unparse(value) if value is not None else "指定なし"
                    key = ast.unparse(call.args[1])
                    if filename == "core/auth" and key == "_demo_key":
                        identifier += ".demo"
                    fact = f"{name} {algorithm}（鍵 {key}）"
                elif name == "hmac.digest":
                    fact = f"HMAC {ast.unparse(call.args[2])}"
                elif filename == "core/browser_session" and name == "signer":
                    fact = "access_token.signer の共有鍵"
                elif name == "SigV4Auth":
                    fact = f"SigV4（サービス {ast.unparse(call.args[1])}）"
                else:
                    continue
                facts.setdefault(identifier, []).append(fact)
    return {name: " / ".join(sorted(values)) for name, values in facts.items()}


def transport(template):
    (distribution,) = template.find_resources("AWS::CloudFront::Distribution").values()
    config = distribution["Properties"]["DistributionConfig"]
    default = config["DefaultCacheBehavior"]
    (api,) = config["CacheBehaviors"]
    origins = {o["Id"]: o for o in config["Origins"]}
    custom = origins[api["TargetOriginId"]]["CustomOriginConfig"]
    s3 = origins[default["TargetOriginId"]]
    oac_id = s3["OriginAccessControlId"]["Fn::GetAtt"][0]
    oac = template.find_resources("AWS::CloudFront::OriginAccessControl")[oac_id]["Properties"][
        "OriginAccessControlConfig"
    ]
    cert = config.get("ViewerCertificate", {})
    cert_type = "CloudFront 既定証明書"
    if "AcmCertificateArn" in cert:
        cert_type = "ACM"
    elif "IamCertificateId" in cert:
        cert_type = "IAM"
    return {
        "viewer": f"既定 {default['ViewerProtocolPolicy']} / {api['PathPattern']} {api['ViewerProtocolPolicy']}",
        "certificate": f"{cert_type} / 最低 TLS ポリシー {cert.get('MinimumProtocolVersion', '指定なし')}",
        "api-origin": f"{custom['OriginProtocolPolicy']} / OriginSSLProtocols {', '.join(custom['OriginSSLProtocols'])}",
        "s3-origin": f"{oac['OriginAccessControlOriginType']} / {oac['SigningBehavior']} / {oac['SigningProtocol']}",
    }


def delivery_facts():
    prefix = tomllib.loads((ROOT / "deploy/config/http.toml").read_text(encoding="utf-8"))["api_prefix"]
    with TemporaryDirectory() as directory:
        assets = Path(directory) / "packages/frontend/dist"
        assets.mkdir(parents=True)
        (assets / "index.html").write_text("台帳\n", encoding="utf-8")
        stack = Stack(App(outdir=str(Path(directory) / "cdk.out")), "Inventory")
        api = gateway.HttpApi.from_http_api_attributes(stack, "Api", http_api_id="inventory")
        secret = sm.Secret.from_secret_name_v2(stack, "Origin", "inventory")
        with patch.object(delivery, "ROOT", Path(directory)):
            delivery.PortalDelivery(stack, "Portal", prefix, api, secret)
        return transport(Template.from_stack(stack))


def source_link(root, ref):
    path, _, symbol = ref.partition("::")
    target = root / path
    nodes = ast.parse(target.read_bytes(), filename=path).body
    node = next(n for n in nodes if getattr(n, "name", None) == symbol)
    return f"[{symbol}](../../../{path}#L{node.lineno})"


def render(facts, catalog, root):
    reviewed = catalog["reviewed"]
    if facts != reviewed:
        changed = sorted(k for k in facts.keys() | reviewed.keys() if facts.get(k) != reviewed.get(k))
        raise ValueError("暗号設定を再照合してください: " + ", ".join(changed))
    rows = catalog["entry"]
    if set(reviewed) != {k for row in rows for k in row["observations"]}:
        raise ValueError("台帳の用途と観測項目の対応が不足しています")
    lines = [
        "<!-- task docs:crypto で生成 -->",
        "",
        "# 継手APIの暗号技術台帳",
        "",
        f"公式資料の照合日 {catalog['review_date']}。{catalog['summary']}",
        "",
        "対象はログイン・API呼び出し用の資格情報と CloudFront の配信経路。設定値は対象リビジョンのコードと固定版CDKの合成結果から取得する。通信ごとの交渉結果は未計測。",
    ]
    for row in rows:
        lines.extend(
            ["", "## " + row["title"], "", row["purpose"], "", "| 項目 | 内容 |", "| --- | --- |"]
        )
        fields = {
            "実装・設定": "<br>".join(f"`{facts[key]}`" for key in row["observations"]),
            "移行対象・判断": row["migration"],
            "AWS 側の依存": row["aws"],
            "変更容易性・影響": row["change"],
            "実装原本": "、".join(source_link(root, ref) for ref in row["code"]),
            "既存の回帰テスト": "、".join(source_link(root, ref) for ref in row["tests"]),
            "移行時の追加検証": row["verify"],
            "公式資料": "、".join(f"[{key}]({catalog['sources'][key]})" for key in row["sources"]),
        }
        lines.extend(f"| {label} | {value} |" for label, value in fields.items())
    return "\n".join(lines) + "\n"


def generate(out=ROOT / "docs/generated"):
    catalog = tomllib.loads(CATALOG.read_text(encoding="utf-8"))
    document = render(authentication(ROOT) | delivery_facts(), catalog, ROOT)
    target = out / PAGE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(document, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    generate()
