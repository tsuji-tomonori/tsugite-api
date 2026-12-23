"""新しい範囲別設定を有効にするための配備前・切戻し前の条件。"""

import json
import re
import tomllib
from pathlib import Path
from typing import TypedDict

REGISTRY = Path("deploy/config/scope-compatibility.toml")
FUNCTIONS = {"backend", "api-auth"}
PROTOCOL = "scoped-write-v1"
# Switch only in the integrated reader/enforcement release, never in the foundation alone.
SOURCE_PROTOCOL = PROTOCOL


class Floor(TypedDict):
    """先に配備・確認した関数の公開番号とコミット。"""

    version: int
    commit: str


def parse_floors(data: object) -> dict[str, Floor]:
    """2経路の両方の版が根拠付きでそろうまで有効化しない。"""
    if not isinstance(data, dict):
        raise ValueError("互換下限の形式が不正です")
    if not data:
        return {}
    if data.keys() != FUNCTIONS:
        raise ValueError("互換下限には backend と api-auth の両方が必要です")
    floors: dict[str, Floor] = {}
    for name, floor in data.items():
        if (
            not isinstance(floor, dict)
            or floor.keys() != {"version", "commit"}
            or type(floor["version"]) is not int
            or floor["version"] < 1
            or not isinstance(floor["commit"], str)
            or not re.fullmatch(r"[0-9a-f]{40}", floor["commit"])
        ):
            raise ValueError("実際の公開番号とコミットを指定してください")
        floors[name] = {"version": floor["version"], "commit": floor["commit"]}
    return floors


def read_registry(root: Path) -> dict[str, Floor]:
    """承認された配備設定を読み込む。"""
    return parse_floors(tomllib.loads((root / REGISTRY).read_text(encoding="utf-8")))


def keep_floors(before: dict[str, Floor], after: dict[str, Floor]) -> None:
    """有効化時の互換下限の削除・引き下げ・履歴の差し替えを拒否する。"""
    for name, current in before.items():
        new = after.get(name)
        if (
            new is None
            or new["version"] < current["version"]
            or (new["version"] == current["version"] and new != current)
        ):
            raise ValueError(f"{name} の互換下限を削除・引き下げ・差し替えできません")


def check_pins(pins: dict[str, int], floors: dict[str, Floor]) -> None:
    """既存の一関数切戻しのうち、公開済み互換下限を下回るものだけを拒否する。"""
    for name, value in pins.items():
        if name in floors and value < floors[name]["version"]:
            raise ValueError(f"{name} の切り戻しは公開済み互換下限より前を指定できません")


def check_source(floors: dict[str, Floor]) -> None:
    """互換実装が揃っていないソースから有効化することを防ぐ。"""
    if floors and SOURCE_PROTOCOL != PROTOCOL:
        raise ValueError("今回の配備ソースに必要な互換処理がありません")


def published_version(value: object) -> int:
    """確定済み版を示す十進文字列または整数以外を受け付けない。"""
    if type(value) is int and value > 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,19}", value):
        return int(value)
    return 0


def check_deployed(floors: dict[str, Floor], outputs: dict[str, str]) -> str:
    """事前配備が必要なときだけ、その同一ワークフローの検証対象SHAを返す。"""
    before = parse_floors(json.loads(outputs.get("ScopedWriteActivationFloors", "{}")))
    keep_floors(before, floors)
    if not floors:
        return ""
    if outputs.get("ScopeCompatibilityProtocol") != PROTOCOL:
        raise ValueError("先行配備に必要な互換処理がありません")
    live = json.loads(outputs.get("LambdaLiveVersions", "{}"))
    published = json.loads(outputs.get("LambdaReleases", "{}"))
    if not isinstance(live, dict) or not isinstance(published, dict):
        raise ValueError("稼働版と公開候補の記録が不正です")
    for name, floor in floors.items():
        actual_live = published_version(live.get(name))
        if before.get(name) == floor:
            if actual_live < floor["version"]:
                raise ValueError(f"{name} の稼働版が既存の互換下限を満たしません")
        else:
            candidate = published.get(name)
            if (
                actual_live != floor["version"]
                or not isinstance(candidate, dict)
                or published_version(candidate.get("version")) != floor["version"]
                or candidate.get("commit") != floor["commit"]
            ):
                raise ValueError(f"{name} の互換版が稼働中であることを先に確認してください")
    if floors == before:
        return ""
    source = outputs.get("ScopeCompatibilitySource", "")
    if not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("先行互換版のGitHub配備を確認できません")
    return source
