"""東京など指定リージョンのCloudFormationスキーマから、掲載する項目の説明と制約を読む。"""

import gzip
import hashlib
import json
import os
import re
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from packages.tools.design import infra_translate

CACHE = Path("build/infra-reference")
SCHEMA_URL = (
    "https://files.pythonhosted.org/packages/12/ee/19b224f0c957d748ed8ed22ecb615f099d5fdc4a9d8c488fae546d423f82/"
    "cfn_lint-1.61.0-py3-none-any.whl"
)
SCHEMA_SHA = "0fe32c20bce54dde16b777f453c071b633a76de75e6ee32e5bb7fc12e052856e"
CDK_URL = "https://registry.npmjs.org/@aws-cdk/aws-service-spec/-/aws-service-spec-0.1.237.tgz"
CDK_SHA = "6b2b93cc4e188f742276b91857b0dec6c3aa84618d2e071b8cfe6e8d52002d7e"
MODEL_URL = "https://argos-net.com/v1/translate-en_ja-1_1.argosmodel"
MODEL_SHA = "16300cc4eaa85320520cabcf433b63d01be40ef6966251de72043a083408f716"
LABELS = {
    "string": "文字列",
    "integer": "整数",
    "number": "数値",
    "boolean": "真偽値",
    "array": "配列",
    "object": "オブジェクト",
    "null": "null",
}
LIMITS = {
    "minimum": "最小",
    "maximum": "最大",
    "exclusiveMinimum": "下限（含まない）",
    "exclusiveMaximum": "上限（含まない）",
    "multipleOf": "倍数",
    "minLength": "最小文字数",
    "maxLength": "最大文字数",
    "minItems": "最小要素数",
    "maxItems": "最大要素数",
    "pattern": "パターン",
    "format": "形式",
}
ATTRIBUTES = {
    "DependsOn": ("先に作成するリソース", "同じテンプレートのリソース参照"),
    "Condition": ("作成条件", "Conditions に定義した条件名"),
    "DeletionPolicy": (
        "スタック削除時の扱い",
        "Delete / Retain / RetainExceptOnCreate / Snapshot（対応リソースのみ）",
    ),
    "UpdateReplacePolicy": (
        "置き換え後の旧リソースの扱い",
        "Delete / Retain / Snapshot（対応リソースのみ）",
    ),
}


def verified_file(url, sha):
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / sha
    if not target.exists():
        with TemporaryDirectory(dir=CACHE) as tmp:
            download = Path(tmp) / "download"
            subprocess.run(
                ["curl", "-fsSL", "--retry", "3", "--max-time", "180", "-o", str(download), url],
                check=True,
            )
            verify(download, sha)
            download.replace(target)
    else:
        verify(target, sha)
    return target


def verify(path, sha):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
            raise ValueError(f"取得ファイルのSHA-256が一致しません: {path}")


def load_schemas(region, types):
    base = "cfnlint/data/schemas"
    with ZipFile(verified_file(SCHEMA_URL, SCHEMA_SHA)) as archive:
        index = json.loads(archive.read(f"{base}/providers/{region}.json"))
        return {
            kind: json.loads(archive.read(f"{base}/resources/{index[kind]}.json"))
            for kind in types
            if kind in index
        }


def add_documentation(schemas):
    """CloudFormationスキーマに説明がない項目をAWS CDKが配布するリソース仕様で補う。"""
    with tarfile.open(verified_file(CDK_URL, CDK_SHA)) as archive:
        member = archive.extractfile("package/db.json.gz")
        if member is None:
            raise ValueError("AWS CDKのリソース仕様を読み込めません")
        spec = json.loads(gzip.decompress(member.read()))["schema"]
    types = {t["$id"]: t for t in spec["typeDefinition"]["entities"]}
    for resource in spec["resource"]["entities"]:
        schema = schemas.get(resource["cloudFormationType"])
        if schema is None:
            continue
        pairs = [(schema, resource)]
        for ref in spec["usesType"]["forward"].get(resource["$id"], []):
            nested = types[ref["$id"]]
            pairs.append((schema.get("definitions", {}).get(nested["name"], {}), nested))
        for node, documented in pairs:
            for key, prop in node.get("properties", {}).items():
                details = documented["properties"].get(key, {}).get("documentation", "")
                if details.startswith(prop.get("description", "")):
                    prop["description"] = details


def resolve(schema, node):
    ref = node.get("$ref", "")
    if ref.startswith("#/definitions/"):
        return schema["definitions"][ref.split("/")[-1]] | node
    return node


def domain(node):
    types = node.get("type", [])
    pieces = [LABELS.get(t, t) for t in ([types] if isinstance(types, str) else types)]
    choices = node.get("enum")
    if not choices:
        description = node.get("description", "")
        explicit = re.search(r"\bvalid values are (.+?)(?:\.(?:\s|$)|$)", description, re.I)
        if explicit and re.fullmatch(r"(?:`+[^`]+`+|\s|,|or|and)+", explicit[1]):
            choices = re.findall(r"`+([^`]+)`+", explicit[1])
        elif "One of the following:" in description:
            choices = re.findall(r"^\s*`+([^`]+)`+\s*:", description, re.M)
    if choices:
        pieces.append("候補 " + " / ".join(str(x) for x in choices))
    pieces.extend(f"{label} {node[key]}" for key, label in LIMITS.items() if key in node)
    return "、".join(pieces) or "スキーマに明記なし"


def summary(description):
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", description).replace("`", "")
    plain = " ".join(plain.split())
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])", plain, maxsplit=1)[0]


def matches(pattern, key):
    try:
        return re.search(pattern, key) is not None
    except re.error:
        return False


def definition(schema, path):
    """配列や組み込み関数、自由形式のJSONでは、制約を適用する項目名も返す。"""
    tokens = re.findall(r"[^.\[\]]+|\[\d+\]", path)
    first = tokens.pop(0)
    if first != "Properties":
        description, allowed = ATTRIBUTES.get(
            first, ("CloudFormationのリソース属性", "属性の仕様を参照")
        )
        return first, description, allowed
    node = schema
    parts: list[str] = []
    for key in tokens:
        if key.startswith("Fn::") or key == "Ref":
            break
        if key.startswith("["):
            child = node.get("items")
            name = "[]"
        elif key in node.get("properties", {}):
            child = node["properties"][key]
            name = ("." if parts else "") + key
        else:
            child = next(
                (v for p, v in node.get("patternProperties", {}).items() if matches(p, key)),
                node.get("additionalProperties"),
            )
            name = ".*"
        if not isinstance(child, dict) or not child:
            break
        child = resolve(schema, child)
        if name in {"[]", ".*"} and not child.get("description"):
            child = child | {"description": node.get("description", "")}
        parts.append(name)
        node = child
    if not parts:
        return tokens[0] if tokens else "Properties", "", "該当するプロパティ定義なし"
    return "".join(parts), node.get("description", ""), domain(node)


def translate_new(sentences):
    """未掲載の英文だけを独立したCPU用の翻訳環境に渡す。"""
    model = verified_file(MODEL_URL, MODEL_SHA)
    with TemporaryDirectory() as tmp:
        batch = Path(tmp) / "batch.json"
        batch.write_text(json.dumps(sentences), encoding="utf-8")
        subprocess.run(
            [
                "uv",
                "run",
                "--no-project",
                "--script",
                infra_translate.__file__,
                str(model),
                str(batch),
            ],
            check=True,
        )
        return json.loads(batch.read_text(encoding="utf-8"))


def translations(sentences, target, translate=translate_new):
    previous = {}
    published = os.getenv("INFRA_PREVIOUS_TRANSLATIONS")
    for snapshot in [Path(published), target] if published else [target]:
        if snapshot.is_file():
            saved = json.loads(snapshot.read_text(encoding="utf-8"))
            if saved.get("model") == MODEL_SHA:
                previous.update(saved["sentences"])
    result = {s: previous[s] for s in sorted(sentences) if s in previous}
    missing = sorted(sentences - result.keys())
    if missing:
        result.update(zip(missing, translate(missing), strict=True))
    for source, japanese in result.items():
        if "authorizer" in source.lower():
            result[source] = japanese.replace("作者", "オーソライザー").replace(
                "オーサライザ", "オーソライザー"
            )
    print(
        f"設定説明 {len(sentences)} 件、既存訳 {len(result) - len(missing)} 件、新規翻訳 {len(missing)} 件"
    )
    return result


def write_changed(path, content):
    data = content.encode("utf-8")
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)
