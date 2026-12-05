"""継手API自身のOpenAPI拡張から配備用のCedarポリシーを生成する。"""

import json
from pathlib import Path

from app.authorization.contract import EXTENSION
from app.authorization.invocation import SCHEMA as INVOCATION_SCHEMA
from app.authorization.policy import SCHEMA as PORTAL_SCHEMA
from app.main import app
from cedarpy import policies_from_json_str, validate_policies

from .cedar_permissions import POLICY_DIR

OUT = POLICY_DIR


def policy_text(action: str, rule: dict, description: str) -> str:
    if not description.strip() or len(description.splitlines()) != 1:
        raise ValueError(f"権限の説明を1行で定義してください: {action}")
    single = {"templates": {}, "staticPolicies": {action: rule}, "templateLinks": []}
    return f"// {action}: {description}\n" + policies_from_json_str(json.dumps(single)).strip()


def generate(document: dict, output: Path) -> None:
    sets = document[EXTENSION]["policies"]
    rendered = {}
    for name, schema in (("portal", PORTAL_SCHEMA), ("invocation", INVOCATION_SCHEMA)):
        policies = sets[name]
        if not policies:
            raise ValueError(f"許可条件がありません: {name}")
        descriptions = document[EXTENSION]["descriptions"][name]
        lines = [
            policy_text(action, rule, descriptions[action]) for action, rule in sorted(policies.items())
        ]
        source = "\n".join(lines) + "\n"
        if not validate_policies(source, schema).validation_passed:
            raise ValueError(f"Cedarポリシーがスキーマに適合しません: {name}")
        rendered[name] = source
    for name, source in rendered.items():
        (output / f"{name}.cedar").write_bytes(source.encode("utf-8"))


if __name__ == "__main__":
    generate(app.openapi(), OUT)
