"""継手API自身のOpenAPI拡張から配備用のCedarポリシーを生成する。"""

from pathlib import Path

from app.authorization.contract import EXTENSION
from app.authorization.invocation import SCHEMA as INVOCATION_SCHEMA
from app.authorization.policy import SCHEMA as PORTAL_SCHEMA
from app.main import app
from cedarpy import validate_policies

from .cedar_permissions import policy_text

OUT = Path(__file__).resolve().parents[2] / "backend/src/app/authorization"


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
