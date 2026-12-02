"""OpenAPI定義を読み取り可能なYAMLに変換する。"""

import json
import re

import yaml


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


def dump_spec(spec, *, sort_keys=False):
    return yaml.dump(spec, Dumper=DefinitionDumper, allow_unicode=True, sort_keys=sort_keys)


def load_spec(source):
    try:
        return json.loads(source)
    except json.JSONDecodeError:
        return yaml.load(source, Loader=DefinitionLoader)
