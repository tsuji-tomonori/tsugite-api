"""証跡を公開する前に、要件別Markdownの各ケースから実行結果を直接確認できることを検査する。"""

import json
import re
import subprocess
import sys
import tomllib
from html import escape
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
            assertions = [p.attrib["value"].split("\t") for p in props if p.get("name") == "assertion"]
            expected = []
            for expr, measured, count in assertions:
                cells = [
                    escape(field, quote=False).replace("|", "&#124;").replace("\n", "<br>")
                    for field in (expr, measured)
                ]
                expected.append(f"| <code>{cells[0]}</code> | {cells[1] or '—'} | {count} |")
            displayed = [line for line in section.splitlines() if line.startswith("| <code>")]
            if (
                not node
                or f"`{node}`" not in section
                or not assertions
                or displayed != expected
                or re.search(r"^結果　成功（[^\n]+ 秒）$", section, re.MULTILINE) is None
                or ((required or images) and not image_ok)
            ):
                errors.append(f"{title}　{node} の検査条件・画像が実行記録と一致しません")
    return errors


def test_item_requires_observed_evidence(tmp_path):
    """通信やログだけのケースを未完了とし、実行したアサーションだけをケースごとに掲載する。"""
    from packages.tools.testing.requirement_evidence import Check, render

    node = "packages/backend/tests/test_catalog.py::test_delete"
    check = Check(node, "packages/backend/tests", "")
    case = ElementTree.fromstring('<testcase name="test_delete"><properties/></testcase>')
    props = case.find("properties")
    for name, value in (
        ("nodeid", node),
        ("command", "python -m pytest -q"),
        ("http_exchange", '["curl -X POST /setup", "HTTP 201"]'),
        ("observation", "データ準備"),
        ("trace_sample", "監査ログの原文"),
    ):
        ElementTree.SubElement(props, "property", name=name, value=value)
    args = ({"削除": [check]}, {node: [case]}, {check.suite}, tmp_path, tmp_path, [])
    assert not render(*args)
    prop = ElementTree.SubElement(
        props, "property", name="assertion", value="status == 204\tstatus=204\t1"
    )
    assert render(*args)
    assert item_errors(tmp_path, ["削除"]) == []
    page = tmp_path / "items/削除.md"
    body = page.read_text()
    assert all(value not in body for value in ("curl -X", "pytest -q`", "データ準備", "監査ログの原文"))
    assert "| <code>status == 204</code> | status=204 | 1 |" in body
    page.write_text(body.replace("status=204", "status=201"))
    assert item_errors(tmp_path, ["削除"])
    prop.set("value", "status == 204")
    assert not render(*args)


def test_replay_result_on_requirement_page(tmp_path):
    """差分対象外でも実装を再生したケースで到達した検査式を要件別ページで確認できる。"""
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
    assert "resp.status_code == step['response']" in page
    assert "uv run --locked --all-packages python -m pytest -q '" + node + "'" in page
    records = [
        json.loads(prop.get("value"))
        for prop in cases[node][0].findall("./properties/property[@name='asserted_http']")
    ]
    denied = [
        (operation, command, json.loads(body), expressions)
        for origin, operation, command, status, body, expressions in records
        if status == "HTTP 403"
    ]
    assert len(denied) == 3
    for operation, command, body, expressions in denied:
        assert operation in page and escape(command, quote=False) in page
        assert operation.split()[1] in command and body["detail"] in page
        assert expressions == ["resp.status_code == step['response']"]
    assert "portal.get(paths[op], headers=call)" in page
    assert "/api/demo/" not in "\n".join(row[1] for row in records)
    assert "このAPIはキーの対象外です" in page and "（本文なし）" in page


if __name__ == "__main__":
    output = Path("evidence")
    from packages.tools.design.requirement_model import REQUIREMENTS

    titles = [requirement.identifier for requirement in REQUIREMENTS]
    problems = item_errors(output, titles)
    for problem in problems:
        print(problem)
    sys.exit(int(not titles or bool(problems)))
