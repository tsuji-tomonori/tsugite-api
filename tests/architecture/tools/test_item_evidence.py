"""証跡を公開する前に、要件別Markdownの各ケースから実行結果を直接確認できることを検査する。"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree


def item_errors(output: Path, titles) -> list[str]:
    errors = []
    for title in titles:
        page = output / "items" / (title + ".md")
        cases = ElementTree.parse(page.with_suffix(".xml")).findall("testcase")
        _, heading, results = page.read_text(encoding="utf-8").partition("\n## 実行したテストと証跡\n")
        if not heading:
            errors.append(f"{title}　テスト結果欄がありません")
            continue
        sections = re.split(r"^### ", results, flags=re.MULTILINE)[1:]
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
            required = {entry.attrib["name"] for entry in case.findall("required-image")}
            visible = {Path(unquote(url)).name for url in images}
            image_ok = (
                bool(images)
                and required <= visible
                and all(
                    unquote(url)[3:] in files and (page.parent / unquote(url)).is_file()
                    for url in images
                )
            )
            blocks = [
                (m[2], m[3])
                for m in re.finditer(r"^(`{3,})(sh|text)\n([\s\S]*?)\n\1$", section, re.MULTILINE)
            ]
            exchanges = [
                json.loads(p.attrib["value"]) for p in props if p.get("name") == "http_exchange"
            ]
            values = [
                p.attrib["value"].strip()
                for p in props
                if p.get("name") in {"observation", "measurement", "finding"}
                and p.get("value", "").strip()
            ]
            expected = [
                block for command, result in exchanges for block in (("sh", command), ("text", result))
            ]
            if values:
                recorded = blocks[-1][1].splitlines() if blocks and blocks[-1][0] == "text" else []
                observed = all(line in recorded for value in values for line in value.splitlines())
            else:
                observed = True
            if images or node.startswith("tests/e2e/browser/"):
                has_proof = image_ok
            else:
                has_proof = (
                    bool(exchanges or values)
                    and observed
                    and len(blocks) == len(expected) + bool(values)
                    and blocks[: len(expected)] == expected
                    and all(cmd.startswith("curl ") for cmd, _ in exchanges)
                    and re.search(r"^結果　成功（[^\n]+ 秒）$", section, re.MULTILINE) is not None
                )
            samples = [
                p.attrib["value"].strip()
                for p in props
                if p.get("name") in {"trace_sample", "access_sample"} and p.get("value", "").strip()
            ]
            visible_samples = re.findall(r"^(`{3,})json\n([\s\S]*?)\n\1$", section, re.MULTILINE)
            samples_ok = sorted(samples) == sorted(value for _, value in visible_samples)
            if not node or f"`{node}`" not in section or not has_proof or not samples_ok:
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
    legacy = ElementTree.SubElement(
        props, "property", name="observation", value="DELETE /api/items/1 → HTTP 204"
    )
    assert not render(*args)
    props.remove(legacy)
    command = "curl -X DELETE https://example.test/api/items/1"
    ElementTree.SubElement(props, "property", name="http_count", value="2")
    trace = '{"request_id": "call-1", "status": 204}'
    ElementTree.SubElement(props, "property", name="trace_sample", value=trace)
    for status in ("HTTP 204", "HTTP 404"):
        ElementTree.SubElement(
            props, "property", name="http_exchange", value=json.dumps([command, status])
        )
    assert render(*args)
    assert item_errors(tmp_path, ["削除"]) == []
    page = tmp_path / "items/削除.md"
    original = page.read_text(encoding="utf-8")
    original = original.replace(
        "## 実行したテストと証跡", "### AC-01\n\n削除後の状態を照合する。\n\n## 実行したテストと証跡"
    )
    page.write_text(original, encoding="utf-8")
    assert item_errors(tmp_path, ["削除"]) == []
    assert "pytest -q" not in original
    for evidence in (command, "HTTP 204", "HTTP 404", trace):
        page.write_text(original.replace(evidence, ""), encoding="utf-8")
        assert item_errors(tmp_path, ["削除"])
    props.remove(props.findall("property[@name='http_exchange']")[0])
    assert not render(*args)


def test_replay_result_on_requirement_page(tmp_path):
    """差分対象外でも実装を再生したケースのコマンドとHTTP応答を要件別ページで確認できる。"""
    from packages.tools.testing.requirement_evidence import AWS, catalog, read_results, render

    root = Path(__file__).resolve().parents[3]
    suite = "packages/backend/tests"
    node = f"{suite}/test_quint_grants.py::test_grant_history[grants.scopeTest]"
    junit = tmp_path / "replay.xml"
    subprocess.run(
        [sys.executable, "-m", "pytest", "-q", node, f"--junitxml={junit}"], cwd=root, check=True
    )
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    requirements, errors = catalog(root, [*config["tool"]["pytest"]["ini_options"]["testpaths"], AWS])
    title = "開発者は、環境別の利用権を検証するとき、サンプル商品のAPIを呼び出すことができる"
    cases, errors_reading = read_results([junit])
    assert not errors and not errors_reading
    assert render({title: requirements[title]}, {}, [], tmp_path, tmp_path, [], replay=cases)
    from packages.tools.design.requirements import requirement_id

    source = next((root / "docs/requirements/items").rglob(title + ".md"))
    name = requirement_id(source.read_text(encoding="utf-8")) or title
    assert item_errors(tmp_path, [name]) == []
    page = (tmp_path / "items" / f"{name}.md").read_text(encoding="utf-8")
    assert "判定　部分実行" in page and f"`{node}`" in page
    assert "curl " in page and "/api/invoke/" in page
    assert "HTTP 403" in page and "HTTP 200" in page


if __name__ == "__main__":
    output = Path("evidence")
    from packages.tools.design.requirement_model import REQUIREMENTS

    titles = [requirement.identifier for requirement in REQUIREMENTS]
    problems = item_errors(output, titles)
    for problem in problems:
        print(problem)
    sys.exit(int(not titles or bool(problems)))
