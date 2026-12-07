"""要件に記載したテストを実行結果と照合し、読める証跡と終了コードを返す。"""

import argparse
import ast
import json
import os
import shutil
import sys
import tomllib
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree

from packages.tools.design.policies import policies
from packages.tools.design.requirement_model import REQUIREMENTS, RequirementSource
from packages.tools.design.requirements import REPOSITORY_ITEMS, requirement_id
from packages.tools.testing.evidence_mask import mask_tree

ITEMS = Path("docs/requirements/items")
AWS = "tests/e2e/aws"
BROWSER = "tests/e2e/browser"
PREFIX = "- 受入テスト "
HTTP_RESULTS = {f"HTTP {status}" for status in range(100, 600)}


@dataclass(frozen=True)
class Check:
    node: str
    suite: str
    shot: str
    required_ids: tuple[str, ...] = ()
    extra_shots: tuple[str, ...] = ()


DUAL_REPLAY_DOMAINS = {"portalaccess", "invocationaccess", "approvalflow"}


def replay_functions(root: Path) -> dict[str, tuple[str, ...]]:
    domains: dict[str, dict[str, str]] = {}
    for path in sorted((root / "packages/backend/tests").glob("test_quint*.py")):
        for fn in ast.parse(path.read_text()).body:
            if not isinstance(fn, ast.FunctionDef):
                continue
            for deco in fn.decorator_list:
                if not isinstance(deco, ast.Call) or len(deco.args) != 2:
                    continue
                source = deco.args[1]
                if (
                    isinstance(source, ast.Call)
                    and isinstance(source.func, ast.Name)
                    and source.func.id == "histories"
                ):
                    domain = ast.literal_eval(source.args[0])
                    level = fn.name.rsplit("_", 1)[-1] if domain in DUAL_REPLAY_DOMAINS else "default"
                    levels = domains.setdefault(domain, {})
                    if level in levels:
                        raise ValueError(f"{domain}: 再生先の重複")
                    levels[level] = f"{path.relative_to(root).as_posix()}::{fn.name}"
    for domain in DUAL_REPLAY_DOMAINS.intersection(domains):
        if set(domains[domain]) != {"unit", "integration"}:
            raise ValueError(f"{domain}: 単体・結合の両方の再生先が必要です")
    return {domain: tuple(levels.values()) for domain, levels in domains.items()}


def catalog(root: Path, suites: Collection[str]) -> tuple[dict[str, list[Check]], list[str]]:
    requirements = {}
    errors = []
    functions: dict[Path, set[str]] = {}
    drivers = replay_functions(root)
    item_directory = root / ITEMS
    if item_directory.resolve() == REPOSITORY_ITEMS:
        entries = [
            (
                item_directory / requirement.path,
                requirement.acceptance.splitlines(),
                [
                    target
                    for condition in requirement.conditions
                    for obs in condition.observations
                    if obs.method == "Quint"
                    for target in obs.targets
                ],
            )
            for requirement in REQUIREMENTS
        ]
    else:
        entries = []
        for item in sorted(item_directory.rglob("*.md")):
            lines = item.read_text(encoding="utf-8").splitlines()
            entries.append(
                (
                    item,
                    lines,
                    [
                        ref
                        for line in lines
                        if line.startswith("> Quint ")
                        for ref in line.partition(" — ")[0].split()[2:]
                    ],
                )
            )
    for item, lines, refs in entries:
        checks = []
        replay_ids = defaultdict(set)
        for ref in refs:
            domain = ref.partition(".")[0]
            if domain in drivers:
                for driver in drivers[domain]:
                    replay_ids[driver].add(ref)
            else:
                errors.append(f"{item.stem}　再生先がありません　{ref}")
        for line in lines:
            if not line.startswith(PREFIX):
                continue
            acceptance, marker, suffix = line.removeprefix(PREFIX).partition("　必須条件 ")
            required_ids = tuple(token[1:-1] for token in suffix.split())
            if marker and (
                not required_ids
                or any(not value or any(char in value for char in "`[]") for value in required_ids)
                or " ".join(f"`{value}`" for value in required_ids) != suffix
                or len(required_ids) != len(set(required_ids))
            ):
                errors.append(f"{item.stem}　必須条件の指定が不正です　{line}")
                continue
            parts = acceptance.split(" / ")
            node = parts[0].strip("`")
            source, _, name = node.partition("::")
            suite = next((s for s in suites if source.startswith(s + "/")), "")
            shots = tuple(part.strip("`") for part in parts[1:])
            shot = shots[0] if shots else ""
            file = root / source
            if (
                len(set(shots)) != len(shots)
                or not suite
                or ".." in Path(source).parts
                or not file.name.startswith("test_")
                or file.suffix != ".py"
                or not file.is_file()
                or not name.startswith("test_")
                or (suite == BROWSER and not shot)
                or any(Path(name).name != name or not name.endswith(".png") for name in shots)
            ):
                errors.append(f"{item.stem}　受入テストの指定が不正です　{line}")
                continue
            if file not in functions:
                try:
                    tree = ast.parse(file.read_bytes(), filename=source)
                except (OSError, SyntaxError) as exc:
                    errors.append(f"{source}　テスト定義を読み込めません　{exc}")
                    functions[file] = set()
                else:
                    functions[file] = {
                        f.name
                        for f in tree.body
                        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
                    }
            if name not in functions[file]:
                errors.append(f"{item.stem}　テスト関数がありません　{node}")
            if node in replay_ids:
                for ref in sorted(replay_ids[node].union(required_ids)):
                    checks.append(Check(f"{node}[{ref}]", suite, shot, extra_shots=shots[1:]))
            else:
                checks.append(Check(node, suite, shot, required_ids, shots[1:]))
        if not checks:
            errors.append(f"{item.stem}　受入テストがありません")
        requirements[item.stem] = checks
    if not requirements:
        errors.append("要件ファイルがありません")
    return requirements, errors


def read_results(reports: Iterable[Path]) -> tuple[dict[str, list[ElementTree.Element]], list[str]]:
    cases = defaultdict(list)
    errors = []
    for report in reports:
        try:
            xml = ElementTree.parse(report)
        except (OSError, ElementTree.ParseError) as exc:
            errors.append(f"JUnitを読み込めません　{report.name}　{exc}")
            continue
        for case in xml.iter("testcase"):
            node = case.find("./properties/property[@name='nodeid']")
            if node is not None and node.get("value"):
                full_id = node.attrib["value"]
                cases[full_id].append(case)
                if "[" in full_id:
                    cases[full_id.partition("[")[0]].append(case)
            if any(case.find(tag) is not None for tag in ("error", "failure")):
                errors.append(
                    f"{report.name}　{case.get('classname', '')}.{case.get('name', '')} が失敗"
                )
    return cases, errors


def collect_image(value: str, artifacts: Path, output: Path) -> str:
    name, _, caption = value.partition("|")
    source = (artifacts / name.replace("\\", "/")).resolve()
    base = (artifacts / "screenshots").resolve()
    if not source.is_relative_to(base) or source.suffix != ".png":
        raise ValueError("スクリーンショットのパスが不正です")
    with source.open("rb") as image:
        header = image.read(24)
        if (
            len(header) != 24
            or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            or min(int.from_bytes(header[i : i + 4], "big") for i in (16, 20)) == 0
        ):
            raise ValueError("PNG画像のヘッダーを読み込めません")
        image.seek(-12, 2)
        if image.read() != b"\x00\x00\x00\x00IEND\xaeB`\x82":
            raise ValueError("PNG画像の末尾が欠落しています")
    relative = Path("screenshots") / source.relative_to(base)
    dest = output / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    label = caption or source.stem
    return f"{label}\n\n![{label}](../{quote(relative.as_posix())})"


def property_values(case: ElementTree.Element, name: str) -> list[str]:
    return [
        value
        for prop in case.findall(f"./properties/property[@name='{name}']")
        if (value := prop.get("value", "").strip())
    ]


def code_block(language: str, content: str) -> list[str]:
    fence = "```"
    while fence in content:
        fence += "`"
    return [fence + language, content, fence, ""]


def observed_evidence(case: ElementTree.Element):
    observations = [
        value
        for key in ("measurement", "finding", "observation")
        for value in property_values(case, key)
    ]
    calls = []
    for raw in property_values(case, "http_exchange"):
        try:
            pair = json.loads(raw)
        except ValueError:
            return [], observations, False
        if not (
            isinstance(pair, list)
            and len(pair) == 2
            and all(isinstance(v, str) for v in pair)
            and pair[0].startswith("curl ")
            and pair[1] in HTTP_RESULTS
        ):
            return [], observations, False
        calls.append(tuple(pair))
    counts = property_values(case, "http_count")
    if counts or calls:
        return calls, observations, bool(calls) and counts == [str(len(calls))]
    legacy_http = any(" → HTTP " in value for value in observations)
    return [], observations, bool(observations) and not legacy_http


def outcome_priority(case: ElementTree.Element, shot: str) -> int:
    for priority, tag in ((4, "error"), (3, "failure"), (2, "skipped")):
        if case.find(tag) is not None:
            return priority
    if not shot:
        return int(not observed_evidence(case)[2])
    return 0


def node_anchor(node: str) -> str:
    return "test-" + sha256(node.encode()).hexdigest()[:16]


def condition_evidence(
    model: RequirementSource, results: dict[str, set[str]]
) -> tuple[list[str], list[str]]:
    """要件内で観測対象を実行したテストへ結び、未実行・誤対応を明示する。"""
    targets: dict[tuple[str, str], set[str]] = defaultdict(set)
    for node in results:
        function, _, case = node.partition("::")[2].partition("[")
        targets["実装検証", function].add(node)
        if case.endswith("]"):
            targets["Quint", case[:-1]].add(node)
    lines = [f"業務目的　{model.purpose}", ""]
    missing = []
    conditions_by_node: dict[str, set[str]] = defaultdict(set)
    for condition in model.conditions:
        lines.extend([f"### {condition.key}", "", condition.text, ""])
        for obs in condition.observations:
            lines.append(f"- {obs.method}　{obs.expected}")
            for target in obs.targets:
                nodes = sorted(targets[obs.method, target])
                if not nodes or (
                    obs.method == "実装検証" and len({node.split("[", 1)[0] for node in nodes}) != 1
                ):
                    message = f"{model.identifier} {condition.key} の検証先を特定できません　{target}"
                    missing.append(message)
                    lines.append(f"  - {message}")
                    continue
                for node in nodes:
                    conditions_by_node[node].add(condition.key)
                    status = "・".join(sorted(results[node]))
                    lines.append(f"  - [`{node}`](#{node_anchor(node)})　{status}")
            if obs.expected.startswith("運用実測："):
                lines.append(
                    "- 運用実績　PRの受入試験では未判定。対象月の試行記録と確定請求を別途集計する。"
                )
        lines.append("")
    lines.extend(["### テストから受入条件を引く", ""])
    for node in sorted(results):
        links = "、".join(f"[{key}](#{key.lower()})" for key in sorted(conditions_by_node[node]))
        lines.append(f"- [`{node}`](#{node_anchor(node)})　{links or '要件単位の受入テスト'}")
    return lines, missing


def render(
    requirements: dict[str, list[Check]],
    cases: dict[str, list[ElementTree.Element]],
    selected: Collection[str],
    artifacts: Path,
    output: Path,
    errors: list[str],
    *,
    portal_only: bool = False,
    require_all: bool = False,
    replay: dict[str, list[ElementTree.Element]] | None = None,
) -> bool:
    output.mkdir(parents=True, exist_ok=True)
    pages = output / "items"
    pages.mkdir(exist_ok=True)
    lines = ["# 要件別のテスト結果", ""]
    commit = os.environ.get("EVIDENCE_COMMIT")
    repository = os.environ.get("GITHUB_REPOSITORY", "tsuji-tomonori/tsugite-api")
    if commit:
        lines.extend([f"対象コミット　`{commit}`", ""])
    suite = ElementTree.Element("testsuite", name="要件別の受入テスト")
    verdicts: Counter[str] = Counter()
    failed = bool(errors)
    models = (
        {Path(item.path).stem: item for item in REQUIREMENTS}
        if ITEMS.resolve() == REPOSITORY_ITEMS
        else {}
    )
    source_items = {} if models else {path.stem: path for path in ITEMS.rglob("*.md")}
    for title, checks in requirements.items():
        source = source_items.get(title, ITEMS / (title + ".md"))
        criteria = []
        heading = title
        page_stem = title
        if title in models:
            model = models[title]
            source = ITEMS / model.path
            page_stem = model.identifier
            heading = model.title.replace("**", "")
        elif title in source_items:
            body = source.read_text(encoding="utf-8")
            if source_id := requirement_id(body):
                page_stem = source_id
                criteria = [f"- {condition.key}　{condition.text}" for condition in policies(body)]
            else:
                policy = body.partition("## 決めた方針\n")[2].partition("### 受入テスト")[0].strip()
                criteria = policy.splitlines()
            heading = body.splitlines()[0].removeprefix("# ").replace("**", "")
        evidence = ElementTree.Element("testsuite", name=title)
        rows = []
        statuses: list[str] = []
        results_by_node: dict[str, set[str]] = {}
        for check in sorted(checks, key=lambda entry: not entry.shot):
            if check.node not in results_by_node:
                rows.extend([f'<a id="{node_anchor(check.node)}"></a>', ""])
                results_by_node[check.node] = set()
            start = len(statuses)
            scheduled = check.suite in selected and not (
                portal_only and check.suite == AWS and not check.node.endswith("::test_cognito_browser")
            )
            replay_required = replay is not None and "[" in check.node
            if not scheduled and not replay_required:
                statuses.append("対象外")
                results_by_node[check.node].add("対象外")
                rows.append(f"- 差分CIの対象外　`{check.node}`")
                continue
            results = cases.get(check.node, []) if scheduled else []
            if "[" in check.node:
                sources = [results] if scheduled else []
                if replay is not None:
                    sources.append(replay.get(check.node, []))
                if any(len(source) != 1 for source in sources):
                    statuses.append("件数不一致")
                    rows.append(f"- 不一致　実行予定のJUnitに再生ケースが1件必要です　`{check.node}`")
                observed = [case for source in sources for case in source]
                if observed:
                    results = [max(observed, key=lambda case: outcome_priority(case, check.shot))]
            if not results:
                statuses.append("未実行")
                rows.append(f"- 未実行　`{check.node}`")
            if results and "[" not in check.node:
                counts = {
                    value.get("value")
                    for case in results
                    for value in case.findall("./properties/property[@name='variants']")
                }
                ids = [case.get("name") for case in results]
                if (counts and counts != {str(len(results))}) or len(ids) != len(set(ids)):
                    statuses.append("件数不一致")
                    rows.append(f"- 不一致　収集した条件とJUnitの件数が一致しません　`{check.node}`")
            observed_nodes = {
                prop.get("value")
                for case in results
                for prop in case.findall("./properties/property[@name='nodeid']")
            }
            for required_id in check.required_ids:
                required_node = f"{check.node}[{required_id}]"
                if required_node not in observed_nodes:
                    statuses.append("未実行")
                    rows.append(f"- 必須条件が未実行　`{required_node}`")
            for case in results:
                case_record = ElementTree.fromstring(ElementTree.tostring(case, encoding="utf-8"))
                evidence.append(case_record)
                if check.shot:
                    for name in (check.shot, *check.extra_shots):
                        ElementTree.SubElement(case_record, "required-image", name=name)
                status = "成功"
                detail = ""
                for tag, label in (("error", "エラー"), ("failure", "失敗"), ("skipped", "スキップ")):
                    problem = case.find(tag)
                    if problem is not None:
                        status = label
                        detail = problem.get("message", "").replace("\n", " ")[:350]
                        break
                images = []
                missing_shots = {check.shot, *check.extra_shots} if check.shot else set()
                for prop in case.findall("./properties/property[@name='screenshot']"):
                    value = prop.get("value", "")
                    name = Path(value.partition("|")[0].replace("\\", "/")).name
                    if name in missing_shots or (status != "成功" and name.startswith("failure-")):
                        try:
                            images.append(collect_image(value, artifacts, output))
                            missing_shots.discard(name)
                        except (OSError, ValueError) as exc:
                            status, detail = "証跡不足", str(exc)
                if status == "成功" and missing_shots:
                    status, detail = "証跡不足", "、".join(sorted(missing_shots))
                desc = case.find("./properties/property[@name='case_description']")
                description = desc.get("value", "") if desc is not None else ""
                identifier = check.node.partition("::")[0] + "::" + case.get("name", "")
                calls, observations, proven = observed_evidence(case)
                if not check.shot and status == "成功" and not proven:
                    status, detail = "証跡不足", "呼び出しと応答の組、または観測結果がありません"
                rows.extend([f"### {description or identifier}", "", f"`{identifier}`", ""])
                rows.extend([f"結果　{status}（{case.get('time', '0')} 秒）", ""])
                if images:
                    rows.extend([*images, ""])
                for key, label in (
                    ("trace_sample", "同じ呼び出しの業務監査とアクセスログ"),
                    ("access_sample", "アクセスログ"),
                ):
                    for sample in property_values(case, key):
                        rows.extend([label, "", *code_block("json", sample)])
                if calls:
                    rows.extend(
                        [
                            "実際のリクエストをcurlで表記しています。BASE_URLは検証先のオリジンです。"
                            "認証情報や個別の入力は環境変数で示し、異なる値には別の番号を付けています。",
                            "",
                        ]
                    )
                    for command, result in calls:
                        rows.extend(code_block("sh", command))
                        rows.extend(code_block("text", result))
                if observations:
                    rows.extend(
                        ["検査した条件・測定値", "", *code_block("text", "\n".join(observations))]
                    )
                if detail:
                    rows.extend([detail, ""])
                statuses.append(status)
            results_by_node[check.node].update(statuses[start:])
        if title in models:
            criteria, missing = condition_evidence(models[title], results_by_node)
            if missing:
                statuses.append("対応不足")
                rows.extend(missing)
        if any(s in {"失敗", "エラー"} for s in statuses):
            verdict = "不合格"
            failed = True
        elif not statuses or any(s not in {"対象外", "成功"} for s in statuses):
            verdict = "検証未完了"
            failed = True
        elif "対象外" in statuses:
            verdict = "部分実行" if "成功" in statuses else "対象外"
            failed |= require_all
        else:
            verdict = "合格"
        verdicts[verdict] += 1
        record = ElementTree.SubElement(suite, "testcase", classname="requirements", name=title)
        if verdict in {"不合格", "検証未完了"}:
            ElementTree.SubElement(record, "failure", message=verdict).text = "\n".join(rows)
        elif verdict != "合格":
            ElementTree.SubElement(record, "skipped", message=verdict)
        page = pages / (page_stem + ".md")
        xml = page.with_suffix(".xml")
        ElementTree.ElementTree(evidence).write(xml, encoding="utf-8", xml_declaration=True)
        page.write_text(
            "\n".join(
                [
                    f"# {heading}",
                    "",
                    f"判定　{verdict}",
                    "",
                    *(
                        [
                            f"対象コミット　`{commit}`",
                            "",
                            f"[検証した要件と変更履歴](https://github.com/{repository}/blob/{commit}/{quote(source.as_posix())})",
                            "",
                        ]
                        if commit
                        else []
                    ),
                    *(["## 受入条件", "", *criteria, ""] if criteria else []),
                    "## 実行したテストと証跡",
                    "",
                    *rows,
                    "",
                    f"[テスト実行記録（JUnit XML）]({quote(xml.name)})",
                    "",
                ]
            ),
            encoding="utf-8",
            newline="\n",
        )
        lines.append(f"- [{verdict}　{heading}](items/{quote(page.name)})")
    if errors:
        record = ElementTree.SubElement(suite, "testcase", classname="ci", name="実行と定義の検査")
        ElementTree.SubElement(record, "error", message="要件検証を完了できません").text = "\n".join(
            errors
        )
        lines.extend(["## 実行または定義のエラー", "", *("- " + error for error in errors), ""])
    lines[2:2] = [
        f"全 {len(requirements)} 要件　"
        + " / ".join(
            f"{label} {verdicts[label]}件"
            for label in ("合格", "不合格", "検証未完了", "部分実行", "対象外")
        ),
        "",
    ]
    suite.set("tests", str(len(suite)))
    for attribute, tag in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
        suite.set(attribute, str(len(suite.findall("testcase/" + tag))))
    ElementTree.ElementTree(suite).write(
        output / "requirements.xml", encoding="utf-8", xml_declaration=True
    )
    index = "\n".join(lines).rstrip() + "\n"
    (output / "report.md").write_text(index, encoding="utf-8", newline="\n")
    mask_tree(output)
    print(lines[2])
    for case in suite:
        if case.find("failure") is not None or case.find("error") is not None:
            print(f"要確認　{case.get('name')}")
    return not failed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--replay", type=Path, help="形式仕様の実装再生JUnit")
    parser.add_argument("--plan", type=Path, help="差分CIが今回実行するテスト層")
    parser.add_argument(
        "--artifacts", type=Path, default=Path("artifacts"), help="今回のJUnitと画像のディレクトリ"
    )
    args = parser.parse_args()
    root = Path.cwd()
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    suites = [*config["tool"]["pytest"]["ini_options"]["testpaths"], AWS]
    requirements, errors = catalog(root, suites)
    if args.check:
        print("\n".join(errors) if errors else f"{len(requirements)}件の要件に受入テストがあります")
        return int(bool(errors))
    artifacts = args.artifacts
    selected = suites
    portal_only = False
    if args.plan and args.plan.is_file():
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        selected = [*plan["suites"], *([AWS] if plan["aws"] else [])]
        portal_only = plan["aws_portal_only"]
    elif args.plan:
        errors.append("今回のCI実行計画がありません")
    reports = []
    if any(s != AWS for s in selected):
        reports.append(artifacts / "junit.xml")
    if AWS in selected:
        reports.append(artifacts / "aws-emulator.xml")
    cases, report_errors = read_results(reports)
    replay = None
    if args.replay:
        replay, replay_errors = read_results([args.replay])
        report_errors.extend(replay_errors)
    return int(
        not render(
            requirements,
            cases,
            selected,
            artifacts,
            root / "evidence",
            errors + report_errors,
            portal_only=portal_only,
            replay=replay,
            require_all=True,
        )
    )


if __name__ == "__main__":
    sys.exit(main())
