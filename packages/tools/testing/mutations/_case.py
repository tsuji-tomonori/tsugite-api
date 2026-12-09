"""変異ケースの対象と検証条件を定義する。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Mutation:
    layer: str
    name: str
    source: str
    before: str
    after: str
    test: str
    observation: str | None = None
