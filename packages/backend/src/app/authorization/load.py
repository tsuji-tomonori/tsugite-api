"""配備されたCedarポリシーを読み込み、初回の評価前にスキーマと照合する。"""

from functools import cache
from pathlib import Path

from cedarpy import PolicySet, Schema, validate_policies


@cache
def policies(name: str, schema: Schema) -> PolicySet:
    source = Path(__file__).with_name(f"{name}.cedar").read_text(encoding="utf-8")
    if not validate_policies(source, schema).validation_passed:
        raise ValueError(f"Cedarポリシーがスキーマに適合しません: {name}")
    return PolicySet.from_str(source)
