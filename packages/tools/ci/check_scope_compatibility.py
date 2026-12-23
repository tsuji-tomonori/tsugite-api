"""PR と配備の前に範囲別設定の互換下限を照合する。"""

import argparse
import json
import subprocess
import tomllib
from pathlib import Path

from packages.infra.src.components import scope_compatibility as release


def main() -> None:
    """CIの比較元または配備前に取得したスタック出力を検査する。"""
    args = argparse.ArgumentParser()
    modes = args.add_mutually_exclusive_group(required=True)
    modes.add_argument("--base")
    modes.add_argument("--stack-outputs", type=Path)
    config = args.parse_args()
    floors = release.read_registry(Path.cwd())
    release.check_source(floors)
    pins = json.loads(Path("deploy/rollback.json").read_text(encoding="utf-8"))
    release.check_pins(pins, floors)
    if config.base:
        subprocess.run(["git", "rev-parse", "--verify", config.base + "^{commit}"], check=True)
        listed = subprocess.check_output(
            ["git", "ls-tree", config.base, "--", str(release.REGISTRY)], text=True
        )
        previous = (
            subprocess.check_output(["git", "show", f"{config.base}:{release.REGISTRY}"], text=True)
            if listed
            else ""
        )
        release.keep_floors(release.parse_floors(tomllib.loads(previous)), floors)
    else:
        rows = json.loads(config.stack_outputs.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or any(
            not isinstance(row, dict)
            or not isinstance(row.get("OutputKey"), str)
            or not isinstance(row.get("OutputValue"), str)
            for row in rows
        ):
            raise ValueError("スタック出力の形式が不正です")
        outputs = {row["OutputKey"]: row["OutputValue"] for row in rows}
        if len(outputs) != len(rows):
            raise ValueError("同じキーのスタック出力が複数あります")
        if source := release.check_deployed(floors, outputs):
            print(source)


if __name__ == "__main__":
    main()
