"""JavaScriptの宣言名をPython正本の共通語彙と照合する。"""

import json
import re
import subprocess
from pathlib import Path

from packages.tools.design.requirement_terms import VOCABULARY

ROOT = Path(__file__).resolve().parents[3]
PARSER = ROOT / "tests/architecture/frontend/javascript_names.cjs"


def errors(declarations: list[dict], aliases: dict[str, str]) -> list[str]:
    """宣言名に旧表記が含まれる箇所を返す。"""
    result = []
    for declaration in declarations:
        name = declaration["name"]
        words = re.sub(r"([A-Z])([A-Z][a-z])", r"\1_\2", name)
        words = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", words).lower()
        for alias, canonical in aliases.items():
            if f"_{alias}_" in f"_{words}_":
                result.append(
                    f"{declaration['path']}:{declaration['line']} "
                    f"{name} の {alias} には {canonical} を使用してください"
                )
    return result


def main() -> None:
    aliases = {
        alias: term["english"] for term in VOCABULARY.values() for alias in term.get("aliases", [])
    }
    completed = subprocess.run(
        ["node", str(PARSER), "--list"], cwd=ROOT, check=True, capture_output=True, text=True
    )
    found = errors(json.loads(completed.stdout), aliases)
    if found:
        raise ValueError("\n".join(found))


if __name__ == "__main__":
    main()
