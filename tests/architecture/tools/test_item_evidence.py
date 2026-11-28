"""証跡を公開する前に、要件別Markdownの各ケースから実行結果を直接確認できることを検査する。"""

import re
import sys
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree


def item_errors(output: Path, titles) -> list[str]:
    errors = []
    for title in titles:
        page = output / "items" / (title + ".md")
        cases = ElementTree.parse(page.with_suffix(".xml")).findall("testcase")
        sections = re.split(r"^### ", page.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]
        if len(cases) != len(sections):
            errors.append(f"{title}　ケース数と本文の検査項目数が一致しません")
            continue
        for case, section in zip(cases, sections, strict=True):
            if any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
                continue
            props = case.findall("./properties/property")
            node = next((p.get("value", "") for p in props if p.get("name") == "nodeid"), "")
            images = re.findall(r"^!\[[^\n]*?\]\((\.\./screenshots/[^)]+)\)$", section, re.MULTILINE)
            files = {
                p.get("value", "").partition("|")[0] for p in props if p.get("name") == "screenshot"
            }
            image_ok = any(
                unquote(url)[3:] in files and (page.parent / unquote(url)).is_file() for url in images
            )
            command = next((p.get("value") for p in props if p.get("name") == "command"), None)
            values = [
                p.get("value")
                for p in props
                if p.get("name") in {"observation", "measurement", "finding"}
            ]
            blocks = {}
            for match in re.finditer(r"^(`{3,})(sh|text)\n([\s\S]*?)\n\1$", section, re.MULTILINE):
                blocks[match[2]] = match[3]
            command_ok = (
                command
                and command == blocks.get("sh")
                and any(value and value in blocks.get("text", "").splitlines() for value in values)
            )
            has_proof = image_ok if node.startswith("tests/e2e/browser/") or images else command_ok
            if not node or f"`{node}`" not in section or not has_proof:
                errors.append(
                    f"{title}　{node} の操作後画像または実行コマンド・観測結果が本文にありません"
                )
    return errors


def test_item_requires_observed_evidence(tmp_path):
    """コマンド・観測結果・画像のいずれかが欠けたケースを他のケースの証跡で合格にできない。"""
    from packages.tools.testing.requirement_evidence import Check, render

    node = "packages/backend/tests/test_catalog.py::test_delete"
    check = Check(node, "packages/backend/tests", "")
    case = ElementTree.fromstring('<testcase name="test_delete"><properties/></testcase>')
    props = case.find("properties")
    ElementTree.SubElement(props, "property", name="nodeid", value=node)
    args = ({"削除": [check]}, {node: [case]}, {check.suite}, tmp_path, tmp_path, [])
    assert not render(*args)
    ElementTree.SubElement(props, "property", name="command", value="python -m pytest -q")
    assert not render(*args)
    ElementTree.SubElement(props, "property", name="observation", value="DELETE /api/items/1 → HTTP 204")
    assert render(*args)
    assert item_errors(tmp_path, ["削除"]) == []
    page = tmp_path / "items/削除.md"
    original = page.read_text(encoding="utf-8")
    for evidence in ("python -m pytest -q", "DELETE /api/items/1 → HTTP 204"):
        page.write_text(original.replace(evidence, ""), encoding="utf-8")
        assert item_errors(tmp_path, ["削除"])


if __name__ == "__main__":
    output = Path("evidence")
    titles = [p.stem for p in Path("docs/requirements/items").glob("*.md")]
    problems = item_errors(output, titles)
    for problem in problems:
        print(problem)
    sys.exit(int(not titles or bool(problems)))
