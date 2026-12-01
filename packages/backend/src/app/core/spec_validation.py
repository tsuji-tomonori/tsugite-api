"""商品に掲載するOpenAPIの構文・スキーマ・内部参照を検証する。"""

import json
import re
from functools import cache
from typing import cast
from urllib.parse import unquote

import yaml
from fastapi import HTTPException
from jsonschema.exceptions import ValidationError
from jsonschema.validators import validator_for
from jsonschema_path import SchemaPath
from openapi_spec_validator.schemas.utils import get_schema_content
from openapi_spec_validator.shortcuts import get_validator_cls
from openapi_spec_validator.validation.keywords import KeywordValidator, SchemaValidator

LIMIT = 500_000
SIZE_ERROR = "定義は500KB以内にしてください。"


class DefinitionLoader(yaml.SafeLoader):
    """JSON互換のスカラーと一意な文字列キーを読み取る。"""

    yaml_implicit_resolvers = {}

    def construct_mapping(self, node, deep=False):
        result = {}
        for key, value in node.value:
            if not isinstance(key, yaml.ScalarNode) or key.value in result:
                raise yaml.constructor.ConstructorError(
                    None, None, "キーは重複のない文字列で指定してください", key.start_mark
                )
            result[key.value] = self.construct_object(value, deep=deep)
        return result


class DefinitionDumper(yaml.SafeDumper):
    """再読込時に数値となる文字列も引用する。"""


for kind, pattern, initials in (
    ("bool", r"(?i:true|false)", list("tTfF")),
    ("null", r"(?:~|(?i:null)|)", ["~", "n", "N", ""]),
    ("int", r"[-+]?(?:0|[1-9][0-9]*)", list("-+0123456789")),
    (
        "float",
        r"[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?|[-+]?[0-9]+[eE][-+]?[0-9]+",
        list("-+.0123456789"),
    ),
):
    for resolver in (DefinitionLoader, DefinitionDumper):
        resolver.add_implicit_resolver(
            "tag:yaml.org,2002:" + kind, re.compile("^(?:" + pattern + ")$"), initials
        )


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise HTTPException(422, f"JSONのキー「{key}」が重複しています。")
        result[key] = value
    return result


def parse_source(source, json_file=False):
    try:
        if len(source.encode()) > LIMIT:
            raise HTTPException(422, SIZE_ERROR)
        try:
            spec = json.loads(source, object_pairs_hook=unique_keys)
            converted = True
        except json.JSONDecodeError as exc:
            if json_file:
                raise HTTPException(422, f"JSONの{exc.lineno}行{exc.colno}列：{exc.msg}") from exc
            spec = yaml.load(source, Loader=DefinitionLoader)
            converted = False
        if not isinstance(spec, dict):
            raise HTTPException(
                422, "定義の先頭にopenapi、info、pathsを持つオブジェクトを指定してください。"
            )
        validate_definition(spec)
        return {
            "spec": spec,
            "yaml_text": yaml.dump(spec, Dumper=DefinitionDumper, allow_unicode=True, sort_keys=False)
            if converted
            else source,
            "converted": converted,
        }
    except yaml.MarkedYAMLError as exc:
        mark = exc.problem_mark
        place = f"{mark.line + 1}行{mark.column + 1}列" if mark else "定義"
        raise HTTPException(
            422, f"YAMLの{place}：{exc.problem}。キーとインデントを確認してください。"
        ) from exc
    except (RecursionError, ValueError, TypeError) as exc:
        raise HTTPException(422, "JSONで表せる値と有限の深さで定義を記述してください。") from exc


def check_references(root, node, path="#"):
    items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for key, value in items:
        location = f"{path}/{str(key).replace('~', '~0').replace('/', '~1')}"
        if key in {"$id", "$dynamicAnchor"}:
            raise HTTPException(422, f"{location}：この項目は商品定義に指定できません。")
        if key in {"$ref", "$recursiveRef", "$dynamicRef"}:
            if not isinstance(value, str) or not value.startswith("#/"):
                raise HTTPException(422, f"{location}：同じファイル内の参照（#/…）を指定してください。")
            target = root
            try:
                for token in unquote(value[2:]).split("/"):
                    part = token.replace("~1", "/").replace("~0", "~")
                    if isinstance(target, list) and re.fullmatch(r"0|[1-9][0-9]*", part):
                        target = target[int(part)]
                    elif isinstance(target, dict):
                        target = target[part]
                    else:
                        raise KeyError(part)
            except (KeyError, IndexError, ValueError) as exc:
                raise HTTPException(422, f"{location}：参照先「{value}」が定義されていません。") from exc
        check_references(root, value, location)


def pointer(parts):
    return "#" + "".join("/" + str(k).replace("~", "~0").replace("/", "~1") for k in parts)


def schema_failure(error, prefix=()):
    while error.context:
        candidates = [e for e in error.context if e.message != "'$ref' is a required property"]
        error = max(
            candidates or error.context, key=lambda e: (len(e.absolute_path), e.validator == "enum")
        )
    place = pointer((*prefix, *error.absolute_path))
    message = error.message.split("\n", 1)[0]
    if " is a required property" in message:
        message = f"必須項目 {message.split(' is ')[0]} を指定してください。"
    elif " is not of type " in message:
        message = f"型が一致しません。期待する型は {message.split(' is not of type ')[-1]} です。"
    elif error.validator == "enum":
        message = f"指定できる値は {error.validator_value} です。"
    else:
        message = f"スキーマに合いません。{message[:300]}"
    return HTTPException(422, f"{place}：{message}")


@cache
def document_validator(version):
    schema = get_schema_content(version)
    return validator_for(schema)(schema)


class LocatedSchema(KeywordValidator):
    """埋め込みスキーマからの相対位置を文書全体の位置に変換する。"""

    def __init__(self, registry):
        super().__init__(registry)
        self.delegate = cast(SchemaValidator, registry["schema"])

    def __call__(self, schema, *args, **kwargs):
        for error in self.delegate(schema, *args, **kwargs):
            raise schema_failure(error, schema.parts)
        return ()


def check_schema(spec):
    version = ".".join(spec["openapi"].split(".")[:2])
    document_validator(version).validate(spec)
    source = SchemaPath.from_dict(spec, handlers={})
    validator = get_validator_cls(spec)(source)
    registry = validator.keyword_validators_registry
    registry["schema"] = LocatedSchema(registry)
    for error in validator.root_validator(source):
        raise schema_failure(error)


def validate_definition(spec):
    try:
        chunks = []
        length = 0
        for chunk in json.JSONEncoder(ensure_ascii=False, allow_nan=False).iterencode(spec):
            length += len(chunk.encode())
            if length > LIMIT:
                raise HTTPException(422, SIZE_ERROR)
            chunks.append(chunk)
        if not str(spec.get("openapi", "")).startswith(("3.0.", "3.1.", "3.2.")):
            raise HTTPException(
                422, "#/openapi：対応するバージョン（3.0、3.1、3.2）を指定してください。"
            )
        if not spec.get("paths"):
            raise HTTPException(422, "#/paths：商品のAPIパスを一つ以上定義してください。")
        check_references(spec, spec)
        check_schema(spec)
    except ValidationError as exc:
        raise schema_failure(exc) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "OpenAPIの値、内部参照、定義の深さを確認してください。") from exc
    return "".join(chunks)
