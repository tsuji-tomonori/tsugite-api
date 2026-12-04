"""継手API自身のOpenAPI拡張から配備用のCedarポリシーを生成する。"""

import json
from pathlib import Path

from app.authorization.contract import EXTENSION
from app.authorization.invocation import SCHEMA as INVOCATION_SCHEMA
from app.authorization.policy import SCHEMA as PORTAL_SCHEMA
from app.main import app
from cedarpy import policies_from_json_str, validate_policies

OUT = Path(__file__).resolve().parents[2] / "backend/src/app/authorization"


def generate(document: dict, output: Path) -> None:
    sets = document[EXTENSION]["policies"]
    rendered = {}
    for name, schema in (("portal", PORTAL_SCHEMA), ("invocation", INVOCATION_SCHEMA)):
        policies = sets[name]
        if not policies:
            raise ValueError(f"許可条件がありません: {name}")
        lines = []
        for action, rule in sorted(policies.items()):
            single = {"templates": {}, "staticPolicies": {action: rule}, "templateLinks": []}
            lines.append(policies_from_json_str(json.dumps(single)).strip())
        source = "\n".join(lines) + "\n"
        if not validate_policies(source, schema).validation_passed:
            raise ValueError(f"Cedarポリシーがスキーマに適合しません: {name}")
        rendered[name] = source
    for name, source in rendered.items():
        (output / f"{name}.cedar").write_bytes(source.encode("utf-8"))


if __name__ == "__main__":
    generate(app.openapi(), OUT)
