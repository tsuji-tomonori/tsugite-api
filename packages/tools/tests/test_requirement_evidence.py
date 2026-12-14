"""実行予定の単体テストにJUnit結果がなければ、要件を未実行として不合格にする。"""

import base64
import json
import runpy
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

from packages.tools.testing import requirement_evidence
from packages.tools.testing.requirement_evidence import (
    BROWSER,
    ITEMS,
    Check,
    catalog,
    read_results,
    render,
    replay_functions,
)

CASE = "packages/tools/tests/test_example.py::test_policy"
CHECK = Check(CASE, "packages/tools/tests", "")


def test_unexecuted_requirement_fails(tmp_path: Path) -> None:
    """実行予定の単体テストにJUnit結果がなければ、要件を未実行として不合格にする。"""
    assert not render({"配備条件": [CHECK]}, {}, {"packages/tools/tests"}, tmp_path, tmp_path, [])
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "検証未完了　配備条件" in report and "未実行" in (tmp_path / "items/配備条件.md").read_text(
        encoding="utf-8"
    )


def test_evidence_masks_credentials(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """要件別MarkdownとJUnitの認証値を伏せ、curl・応答コード・照合IDは維持する。"""
    mistaken_key = "key" + "-" + "0a" * 16
    api_secret = "tsu" + "_" + "0a" * 16 + "." + "z" * 48
    external_secret = "example secret"
    case = ElementTree.Element("testcase", name="test_policy")
    props = ElementTree.SubElement(case, "properties")
    trace = json.dumps(
        {
            "subject": mistaken_key,
            "secret": external_secret,
            "Authorization": api_secret,
            "request_id": "trace-018",
            "status": 200,
        }
    )
    command = 'curl -X GET -H "Authorization: Bearer ' + api_secret + '" "${BASE_URL}/items"'
    for name, value in (
        ("nodeid", CASE),
        ("trace_sample", trace),
        ("assertion", "status == 200\tstatus=200\t1"),
        ("password", external_secret),
        ("http_count", "1"),
        ("http_exchange", json.dumps([command, "HTTP 200"])),
    ):
        ElementTree.SubElement(props, "property", name=name, value=value)
    output = tmp_path / "evidence"
    assert render({"証跡": [CHECK]}, {CASE: [case]}, {CHECK.suite}, tmp_path, output, [])
    page = (output / "items/証跡.md").read_text(encoding="utf-8")
    xml = ElementTree.parse(output / "items/証跡.xml")
    saved = {p.attrib["name"]: p.attrib["value"] for p in xml.findall(".//property")}
    assert json.loads(saved["trace_sample"]) == {
        "subject": "[REDACTED]",
        "secret": "[REDACTED]",
        "Authorization": "[REDACTED]",
        "request_id": "trace-018",
        "status": 200,
    }
    assert saved["password"] == "[REDACTED]"
    masked_curl, status = json.loads(saved["http_exchange"])
    assert masked_curl not in page and "Bearer [REDACTED]" in masked_curl
    assert "${BASE_URL}/items" in masked_curl and status == "HTTP 200"
    assert "status == 200" in page and "trace-018" not in page
    assert all(value not in page for value in (mistaken_key, api_secret, external_secret))
    from packages.tools.testing.evidence_mask import mask_tree

    html = output / "report.html"
    html.write_text(
        '<code>{"secret": &quot;'
        + external_secret
        + "&quot;, &quot;password&quot;: &quot;"
        + external_secret
        + "&quot;}</code>",
        encoding="utf-8",
    )
    # JSONがHTMLエスケープされた成果物でも値が残らない。
    html.write_text(html.read_text(encoding="utf-8").replace('"', "&quot;"), encoding="utf-8")
    mask_tree(output)
    assert external_secret not in html.read_text(encoding="utf-8")
    request.node.user_properties.append(
        ("finding", "認証値を伏せたMarkdownとJUnitを照合し、curl・HTTP 200・照合IDの保持を確認")
    )


def test_skipped_requirement_fails(tmp_path: Path) -> None:
    """同じ要件の一部の条件だけをスキップしても要件を合格にしない。"""
    passed = ElementTree.fromstring('<testcase name="test_policy[ok]"/>')
    skipped = ElementTree.fromstring('<testcase name="test_policy[missing]"><skipped/></testcase>')
    assert not render(
        {"配備条件": [CHECK]},
        {CASE: [passed, skipped]},
        {"packages/tools/tests"},
        tmp_path,
        tmp_path,
        [],
    )
    assert "スキップ" in (tmp_path / "items/配備条件.md").read_text(encoding="utf-8")
    suite = ElementTree.parse(tmp_path / "requirements.xml").getroot()
    assert suite.get("tests") == "1" and suite.get("failures") == "1"


def test_required_browser_capture(tmp_path: Path) -> None:
    """ブラウザーの成功結果には対応する実画像を必要とし、画像を相対リンクから参照できる。"""
    check = Check("tests/e2e/browser/test_ui.py::test_ui", BROWSER, "catalog.png")
    case = ElementTree.fromstring('<testcase name="test_ui"><properties/></testcase>')
    results = {check.node: [case]}
    output = tmp_path / "evidence"
    errors: list[str] = []
    args = ({"商品検索": [check]}, results, {BROWSER}, tmp_path, output, errors)
    assert not render(*args)
    path = "screenshots/ui/catalog.png"
    properties = case.find("properties")
    assert properties is not None
    ElementTree.SubElement(properties, "property", name="screenshot", value=path + "|検索画面")
    assert not render(*args)
    (tmp_path / path).parent.mkdir(parents=True)
    (tmp_path / path).write_bytes(b"\x89PNG\r\n\x1a\n")
    assert not render(*args)
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+X2ioAAAAASUVORK5CYII="
    )
    (tmp_path / path).write_bytes(image[:-12])
    assert not render(*args)
    assert "末尾が欠落" in (output / "items/商品検索.md").read_text()
    screenshot = properties.find("property[@name='screenshot']")
    screenshot.set("value", "screenshots/../catalog.png|検索画面")
    (tmp_path / "catalog.png").write_bytes(image)
    assert not render(*args)
    assert "パスが不正" in (output / "items/商品検索.md").read_text()
    screenshot.set("value", path + "|検索画面")
    ElementTree.SubElement(properties, "property", name="assertion", value="visible\tvisible=True\t1")
    ElementTree.SubElement(properties, "property", name="screenshot", value="screenshots/unrelated.png")
    (tmp_path / path).write_bytes(image)
    assert render(*args)
    pair = Check(check.node, BROWSER, "catalog.png", extra_shots=("detail.png",))
    assert not render({"商品検索": [pair]}, *args[1:])
    (tmp_path / "screenshots/ui/detail.png").write_bytes(image)
    ElementTree.SubElement(
        properties, "property", name="screenshot", value="screenshots/ui/detail.png|詳細"
    )
    assert render({"商品検索": [pair]}, *args[1:])
    assert (output / "screenshots/ui/detail.png").is_file()
    assert (output / path).read_bytes() == (tmp_path / path).read_bytes()
    detail = (output / "items/商品検索.md").read_text(encoding="utf-8")
    assert "![検索画面](../screenshots/ui/catalog.png)" in detail
    assert ElementTree.parse(output / "items/商品検索.xml").find("testcase") is not None
    ElementTree.SubElement(case, "failure", message="期待する候補がありません")
    assert not render(*args)


@pytest.mark.parametrize(
    ("images", "valid"),
    (
        pytest.param(
            "`catalog.png`",
            True,
            id="single",
            marks=pytest.mark.case_detail("単一の画像名を受理する。"),
        ),
        pytest.param(
            "`catalog.png` / `detail.png`",
            True,
            id="each",
            marks=pytest.mark.case_detail("画像名を分けて指定できる。"),
        ),
        pytest.param(
            "`catalog.png`, `detail.png`",
            False,
            id="comma",
            marks=pytest.mark.case_detail("カンマで連結した画像名をブラウザー実行前に拒む。"),
        ),
        pytest.param(
            "catalog.png",
            False,
            id="unquoted",
            marks=pytest.mark.case_detail("画像名を囲むバッククォートがなければ拒む。"),
        ),
    ),
)
def test_check_acceptance_image_names(tmp_path, monkeypatch, capsys, images, valid):
    """実行結果がない段階の受入定義検査で、各画像名の書式を照合する。"""
    source = tmp_path / BROWSER / "test_ui.py"
    source.parent.mkdir(parents=True)
    source.write_text("def test_ui(): pass\n")
    directory = tmp_path / ITEMS
    directory.mkdir(parents=True)
    row = f"- 受入テスト `{BROWSER}/test_ui.py::test_ui` / {images}"
    (directory / "商品検索.md").write_text(row + "\n")
    (tmp_path / "pyproject.toml").write_text(f'[tool.pytest.ini_options]\ntestpaths=["{BROWSER}"]\n')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["evidence", "--check"])
    assert requirement_evidence.main() == (0 if valid else 1), "[acceptance-image-filenames]"
    notice = capsys.readouterr().out
    if valid:
        assert "1件の要件に受入テストがあります" in notice
    else:
        assert "商品検索" in notice and row in notice
    assert not (tmp_path / "artifacts").exists()


def test_scope_and_missing_definition(tmp_path: Path) -> None:
    """差分対象外を成功から区別し、テスト未登録の要件と消えた関数を検知する。"""
    items = tmp_path / ITEMS
    items.mkdir(parents=True)
    (items / "要求.md").write_text("# 要求\n", encoding="utf-8")
    _, errors = catalog(tmp_path, {"packages/tools/tests"})
    assert errors
    source = tmp_path / CASE.partition("::")[0]
    source.parent.mkdir(parents=True)
    source.write_text("def test_old(): pass\n", encoding="utf-8")
    (items / "要求.md").write_text(f"- 受入テスト `{CASE}`\n", encoding="utf-8")
    requirements, errors = catalog(tmp_path, {"packages/tools/tests"})
    assert errors and not render(requirements, {}, set(), tmp_path, tmp_path, errors)
    source.write_text("def test_policy(): pass\n", encoding="utf-8")
    requirements, errors = catalog(tmp_path, {"packages/tools/tests"})
    assert not errors and render(requirements, {}, set(), tmp_path, tmp_path, errors)
    assert "対象外　要求" in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_junit_errors_survive_reporting(tmp_path: Path) -> None:
    """収集エラーや破損したJUnitがあれば、取得済みの結果を残してCIを失敗させる。"""
    junit = tmp_path / "results.xml"
    junit.write_text(
        f'<testsuite><testcase name="test_policy"><properties><property name="nodeid" value="{CASE}"/>'
        '</properties></testcase><testcase name="collect"><error/></testcase></testsuite>'
    )
    results, errors = read_results([junit, tmp_path / "absent.xml"])
    assert len(results[CASE]) == 1 and len(errors) == 2
    assert not render(
        {"配備条件": [CHECK]}, results, {"packages/tools/tests"}, tmp_path, tmp_path, errors
    )


def test_missing_parameter_result_fails(tmp_path: Path) -> None:
    """収集した条件の一部だけが成功したJUnitでは、実行予定の要件を合格にしない。"""
    case = ElementTree.fromstring(
        '<testcase name="test_policy[a]"><properties>'
        '<property name="variants" value="2"/></properties></testcase>'
    )
    assert not render(
        {"配備条件": [CHECK]}, {CASE: [case]}, {"packages/tools/tests"}, tmp_path, tmp_path, []
    )


def test_evidence_links_verified_requirement(tmp_path, monkeypatch):
    """要件別レポートから検証時点のコミットにある日本語名の原本へ移動できる。"""
    from urllib.parse import unquote

    monkeypatch.setenv("EVIDENCE_COMMIT", "a" * 40)
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/catalog")
    assert render({"配備条件": [CHECK]}, {}, set(), tmp_path, tmp_path, [])
    page = unquote((tmp_path / "items/配備条件.md").read_text())
    assert f"https://github.com/example/catalog/blob/{'a' * 40}/{ITEMS.as_posix()}/配備条件.md" in page


def test_requirement_uses_only_its_replay_case(tmp_path: Path) -> None:
    """要件に指定した形式ケースだけを差分対象外でも掲載し、欠落・重複や二重実行時の失敗を隠さない。"""
    directory = tmp_path / ITEMS
    directory.mkdir(parents=True)
    source = Path("packages/backend/tests/test_quint_demo.py")
    (tmp_path / source.parent).mkdir(parents=True)
    (tmp_path / source).write_text(
        '@pytest.mark.parametrize("states", histories("demo"))\ndef test_history(states): pass\n'
    )
    node = f"{source.as_posix()}::test_history"
    (directory / "動作.md").write_text(
        f"> Quint demo.oneTest — 操作後の状態を観測する。\n- 受入テスト `{node}`\n"
    )
    suite = source.parent.as_posix()
    requirements, errors = catalog(tmp_path, [suite])
    assert not errors
    report = ElementTree.Element("testsuite")
    for ref in ("demo.oneTest", "demo.otherTest"):
        case = ElementTree.SubElement(report, "testcase", name=f"test_history[{ref}]")
        props = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(props, "property", name="nodeid", value=f"{node}[{ref}]")
        ElementTree.SubElement(props, "property", name="variants", value="2")
        ElementTree.SubElement(props, "property", name="command", value="python -m pytest -q")
        ElementTree.SubElement(props, "property", name="assertion", value="state == expected\t\t1")
    junit = tmp_path / "results.xml"
    ElementTree.ElementTree(report).write(junit)
    replay, errors = read_results([junit])
    assert not errors
    output = tmp_path / "report"

    def build(regular, selected):
        return render(requirements, regular, selected, tmp_path, output, [], replay=replay)

    assert build({}, [])
    assert build(replay, [suite])
    assert render(requirements, replay, [suite], tmp_path, output, [])
    xml = output / "items/動作.xml"
    assert [case.get("name") for case in ElementTree.parse(xml).iter("testcase")] == [
        "test_history[demo.oneTest]"
    ]
    assert not build({}, [suite])
    regular, _ = read_results([junit])
    expected = f"{node}[demo.oneTest]"
    for source in (replay, regular):
        props = source[expected][0].find("properties")
        observation = props.find("property[@name='assertion']")
        props.remove(observation)
        assert not build(regular, [suite])
        assert "証跡不足" in (output / "items/動作.md").read_text()
        props.append(observation)
    ElementTree.SubElement(regular[expected][0], "skipped")
    assert not build(regular, [suite])
    ElementTree.SubElement(replay[expected][0], "failure")
    assert not build(regular, [suite])
    assert ElementTree.parse(xml).find(".//failure") is not None
    ElementTree.SubElement(regular[expected][0], "error", message="実行準備に失敗")
    assert not build(regular, [suite])
    assert ElementTree.parse(xml).find(".//error").get("message") == "実行準備に失敗"
    replay[expected] = [report[0], report[0]]
    assert not build({}, [])
    del replay[expected]
    assert not build(regular, [suite])
    assert not build({}, [])

    item = directory / "動作.md"
    item.write_text(item.read_text().rstrip() + "　必須条件 `demo.oneTest` `demo.otherTest`\n")
    requirements, errors = catalog(tmp_path, [suite])
    assert not errors
    assert [check.node for check in requirements["動作"]] == [expected, f"{node}[demo.otherTest]"]
    assert not build({}, [])


def test_replay_catalogue_rejects_missing_and_duplicate_drivers(tmp_path):
    """未知のドメインや二重登録を拒否し、補助関数や無関係な装飾子を再生先に数えない。"""
    suite = "packages/backend/tests"
    source = tmp_path / suite / "test_quint_審査.py"
    source.parent.mkdir(parents=True)
    declaration = '@pytest.mark.parametrize("states", histories("review"))'
    source.write_text(
        f'import pytest\n@helper\n@other("states", fixtures())\n{declaration}\ndef test_replay(states): pass\n'
    )
    node = f"{suite}/{source.name}::test_replay"
    assert replay_functions(tmp_path) == {"review": (node,)}
    items = tmp_path / ITEMS
    items.mkdir(parents=True)
    assert catalog(tmp_path, [suite]) == ({}, ["要件ファイルがありません"])
    (items / "審査.md").write_text(f"> Quint absent.runTest — 結果を照合する。\n- 受入テスト `{node}`\n")
    _, errors = catalog(tmp_path, [suite])
    assert any("再生先がありません　absent.runTest" in error for error in errors)
    source.write_text(source.read_text() + f"{declaration}\ndef test_duplicate(states): pass\n")
    with pytest.raises(ValueError, match="review: 再生先の重複"):
        replay_functions(tmp_path)


def test_cedar_evidence_requires_both_levels(tmp_path):
    """同じ権限ケースの単体・結合を別々に記録し、片側だけの登録を拒否する。"""
    suite = "packages/backend/tests"
    source = tmp_path / suite / "test_quint_cedar.py"
    source.parent.mkdir(parents=True)
    case = "portalaccess.memberTest"
    declaration = '@pytest.mark.parametrize("states", histories("portalaccess"))'
    source.write_text(f"{declaration}\ndef test_portal_unit(states): pass\n")
    with pytest.raises(ValueError, match="単体・結合"):
        replay_functions(tmp_path)
    source.write_text(source.read_text() + f"{declaration}\ndef test_portal_integration(states): pass\n")
    items = tmp_path / ITEMS
    items.mkdir(parents=True)
    nodes = [f"{suite}/{source.name}::test_portal_{level}" for level in ("unit", "integration")]
    (items / "認可.md").write_text(
        f"> Quint {case} — 認可を照合する。\n" + "".join(f"- 受入テスト `{node}`\n" for node in nodes)
    )
    requirements, errors = catalog(tmp_path, [suite])
    assert not errors
    assert [check.node for check in requirements["認可"]] == [f"{node}[{case}]" for node in nodes]


def test_invalid_and_unreadable_test_definitions_are_reported(tmp_path):
    """不正な受入テストの指定や構文エラーを記録し、同じソースにある他の関数も未確認とする。"""
    suite = "packages/tools/tests"
    source = tmp_path / suite / "test_policy.py"
    source.parent.mkdir(parents=True)
    source.write_text("def test_policy(:")
    directory = tmp_path / ITEMS
    directory.mkdir(parents=True)
    (directory / "検査.md").write_text(
        f"- 受入テスト `{suite}/../outside.py::test_bad`\n"
        f"- 受入テスト `{suite}/test_policy.py::test_policy`\n"
        f"- 受入テスト `{suite}/test_policy.py::test_again`\n"
    )
    _, errors = catalog(tmp_path, [suite])
    assert sum("テスト定義を読み込めません" in error for error in errors) == 1
    assert sum("テスト関数がありません" in error for error in errors) == 2
    assert any("受入テストの指定が不正" in error for error in errors)


def test_required_junit_sources_at_cli(tmp_path, monkeypatch):
    """差分計画・再生・AWSの必須JUnitを取り違えず、欠落と成功時の実測値を証跡に残す。"""
    monkeypatch.chdir(tmp_path)
    suite = "tests/e2e/aws"
    source = tmp_path / suite / "test_live.py"
    source.parent.mkdir(parents=True)
    source.write_text("def test_cognito_browser(): pass\ndef test_aws_data(): pass\n")
    directory = tmp_path / ITEMS
    directory.mkdir(parents=True)
    node = f"{suite}/test_live.py::test_cognito_browser"
    (directory / "画面.md").write_text(
        f"- 受入テスト `{node}`\n- 受入テスト `{suite}/test_live.py::test_aws_data`\n"
    )
    (tmp_path / "pyproject.toml").write_text("[tool.pytest.ini_options]\ntestpaths=[]\n")
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    aws = artifacts / "aws-emulator.xml"
    aws.write_text(
        f'<testsuite><testcase name="test_cognito_browser"><properties><property name="nodeid" '
        f'value="{node}"/><property name="assertion" value="status == 200&#9;status=200&#9;1"/>'
        '<property name="command" value="python -m pytest -q tests/e2e/aws"/>'
        "</properties></testcase></testsuite>"
    )
    plan = artifacts / "plan.json"
    replay = artifacts / "replay.xml"
    monkeypatch.setattr(sys, "argv", ["evidence", "--plan", str(plan), "--replay", str(replay)])
    assert requirement_evidence.main() == 1
    report = tmp_path / "evidence/report.md"
    assert "今回のCI実行計画がありません" in report.read_text()
    plan.write_text(json.dumps({"suites": [], "aws": True, "aws_portal_only": True}))
    assert requirement_evidence.main() == 1
    assert "JUnitを読み込めません　replay.xml" in report.read_text()
    replay.write_text("<testsuite/>")
    with pytest.raises(SystemExit) as result:
        runpy.run_path(requirement_evidence.__file__, run_name="__main__")
    assert result.value.code == 1
    page = (tmp_path / "evidence/items/画面.md").read_text()
    assert "部分実行" in page and "status == 200" in page and "対象外" in page
    monkeypatch.setattr(sys, "argv", ["evidence", "--replay", str(replay)])
    assert requirement_evidence.main() == 1
    assert "検証未完了" in (tmp_path / "evidence/items/画面.md").read_text()
    aws.unlink()
    assert requirement_evidence.main() == 1
    assert "JUnitを読み込めません　aws-emulator.xml" in report.read_text()


def test_required_parameter_ids_survive_collection_changes(tmp_path):
    """今回収集できた一条件が成功しても、要件に指定した別の条件が消えたら未完了とする。"""
    source = tmp_path / CASE.partition("::")[0]
    source.parent.mkdir(parents=True)
    source.write_text("def test_policy(): pass\n")
    items = tmp_path / ITEMS
    items.mkdir(parents=True)
    item = items / "条件.md"
    suite = {"packages/tools/tests"}
    marker = f"- 受入テスト `{CASE}`　必須条件 "
    item.write_text(marker + "`allow` `deny`\n")
    catalogue_items, errors = catalog(tmp_path, suite)
    assert not errors

    def result(identifier, outcome=""):
        return (
            f'<testcase name="test_policy[{identifier}]"><properties>'
            f'<property name="nodeid" value="{CASE}[{identifier}]"/>'
            '<property name="command" value="python -m pytest"/>'
            f'<property name="assertion" value="valid&#9;valid=True&#9;1"/></properties>{outcome}</testcase>'
        )

    junit = tmp_path / "junit.xml"
    for second, expected in (("", False), (result("deny", "<skipped/>"), False), (result("deny"), True)):
        junit.write_text(f"<testsuite>{result('allow')}{second}</testsuite>")
        cases, errors = read_results([junit])
        assert render(catalogue_items, cases, suite, tmp_path, tmp_path, errors) is expected
        if not second:
            assert CASE + "[deny]" in (tmp_path / "items/条件.md").read_text()
    for invalid in ("", "`deny` `deny`", "deny"):
        item.write_text(marker + invalid + "\n")
        assert catalog(tmp_path, suite)[1]


def test_complete_gate_rejects_excluded_suite(tmp_path):
    """必須の受入層が実行対象から外れると、全件合格のゲートが失敗する。"""
    assert not render({"配備条件": [CHECK]}, {}, [], tmp_path, tmp_path, [], require_all=True)


def test_acceptance_targets_link_to_exact_results(tmp_path, monkeypatch):
    """同じ要件内の別テストでは受入条件を満たせず、指定テストごとの結果を証跡から引ける。"""
    from dataclasses import replace

    from packages.tools.design.policies import Observation, Policy

    model = replace(
        requirement_evidence.REQUIREMENTS[0],
        path="照合.md",
        conditions=(
            Policy(
                "AC-01",
                "状態を照合する。",
                (Observation("実装検証", ("test_policy",), "確定した状態を照合する。"),),
            ),
        ),
    )
    monkeypatch.setattr(requirement_evidence, "REQUIREMENTS", (model,))
    case = ElementTree.fromstring(
        '<testcase name="test_policy"><properties><property name="assertion" value="result == expected&#9;&#9;1"/>'
        "</properties></testcase>"
    )
    assert render({"照合": [CHECK]}, {CASE: [case]}, {CHECK.suite}, tmp_path, tmp_path, [])
    page = tmp_path / "items" / f"{model.identifier}.md"
    body = page.read_text()
    anchor = requirement_evidence.node_anchor(CASE)
    assert f"#{anchor})　成功" in body and f'id="{anchor}"' in body
    unrelated = replace(CHECK, node=CASE.replace("test_policy", "test_unrelated"))
    assert not render(
        {"照合": [unrelated]}, {unrelated.node: [case]}, {CHECK.suite}, tmp_path, tmp_path, []
    )
    assert "検証未完了" in page.read_text() and "検証先を特定できません" in page.read_text()


def test_assertions_follow_executed_branches(tmp_path):
    """分岐で実行した条件と補助関数の照合だけを記録し、ループと期待例外を正しく数える。"""
    import importlib.util
    from types import SimpleNamespace

    from tests.support import item_observations

    path = tmp_path / "test_example.py"
    path.write_text(
        "import pytest\n"
        "def verify(value):\n"
        "    assert value < 3\n"
        "def run():\n"
        "    value = 2\n"
        "    if value == 1: assert value == 1\n"
        "    for _ in range(2):\n"
        "        verify(value)\n"
        "    with pytest.raises(ValueError):\n"
        "        int('無効')\n"
    )
    spec = importlib.util.spec_from_file_location("example", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    item = SimpleNamespace(
        nodeid=CASE,
        path=path,
        config=SimpleNamespace(rootpath=tmp_path),
        user_properties=[],
        stash=pytest.Stash(),
    )
    assert not item_observations.acceptance_cases(tmp_path / "旧版")
    items = tmp_path / ITEMS
    items.mkdir(parents=True)
    (items / "検査.md").write_text(f"- 受入テスト `{CASE}` / `screen.png`\n")
    executed = []
    item.stash[item_observations.STEP_OBSERVER] = lambda frame, expr: executed.append(
        (frame.f_lineno, expr)
    )
    observer = item_observations.pytest_runtest_call(item)
    next(observer)
    module.run()
    with pytest.raises(StopIteration):
        next(observer)
    assert executed == [(3, "value < 3"), (3, "value < 3"), (9, "pytest.raises(ValueError)")]
    assert item.user_properties == [
        ("assertion", "value < 3\tvalue=2\t2"),
        ("assertion", "pytest.raises(ValueError)\t\t1"),
    ]


def test_asserted_http_hides_credentials_and_preserves_response():
    """要求と応答の認証値を伏せ、操作・入力・実際の本文と空応答を区別する。"""
    import httpx

    from tests.support.asserted_http import exchange

    secret = "private-fixture-token"
    request = httpx.Request(
        "POST",
        "https://portal.test/api/requests?limit=2&token=" + secret,
        headers={"Authorization": "Bearer " + secret},
        json={"action": "approve", "client_secret": secret},
    )
    response = httpx.Response(403, request=request, json={"detail": "権限不足", "tokens": [secret]})
    variables = {}
    operation, command, status, body = exchange(response, variables)
    assert (operation, status) == ("POST /api/requests", "HTTP 403")
    assert json.loads(body) == {"detail": "権限不足", "tokens": "[REDACTED]"}
    assert '"action": "approve"' in command and "${AUTHORIZATION}" in command and "limit" in command
    assert secret not in command + body
    response = httpx.Response(204, request=httpx.Request("DELETE", "https://portal.test/api/requests"))
    assert exchange(response, variables)[3] == "（本文なし）"
    assert exchange(httpx.Response(200), variables) is None
