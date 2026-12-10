"""開発要件ごとの検査を実行し、観測した結果と再現コマンドを証跡にまとめる。"""

import argparse
import ast
import shlex
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

from packages.tools.design.development_rules import (
    DEVELOPMENT_RULES,
    RULE_CATEGORIES,
    RULE_DETAILS,
    RULES_WITH_CONFIGURED_NUMBERS,
)

ROOT = Path(__file__).resolve().parents[3]
DIRECTORY = Path("docs/dev-rules")
LEGACY_DIRECTORY = Path("dev-rule")
CANONICAL_SOURCE = "packages/tools/design/development_rules.py"


@dataclass(frozen=True)
class Rule:
    identifier: str
    path: Path
    condition: str
    checks: tuple[str, ...]
    category: str
    title: str
    scope: str
    reason: str
    numeric: tuple[str, tuple[tuple[str, str], ...]] | None


def rule_metadata(details):
    found = {}
    for identifier, category, title, scope, reason, numeric in details:
        if identifier in found:
            raise ValueError(f"{identifier}: 掲載情報が重複しています")
        if category not in RULE_CATEGORIES:
            raise ValueError(f"{identifier}: 開発ルールの分類が不明です: {category}")
        if not scope.strip() or not reason.strip():
            raise ValueError(f"{identifier}: 対象と理由は省略できません")
        if numeric is not None:
            explanation, references = numeric
            if not explanation.strip() or not references:
                raise ValueError(f"{identifier}: 数値の理由と参照資料を指定してください")
            for label, url in references:
                source = urlsplit(url)
                if (
                    not label.strip()
                    or any(c in label for c in "[]\r\n")
                    or source.scheme != "https"
                    or not source.netloc
                    or any(c.isspace() or c in "()" for c in url)
                ):
                    raise ValueError(f"{identifier}: 数値の参照資料を確認してください")
        found[identifier] = (category, title, scope, reason, numeric)
    return found


def mentions_numeric_limit(text):
    """数値に続く単位や比較語から、数字を含む規則に根拠欄が必要か判定する。"""
    units = ("%", "％", "px", "秒", "行", "以下", "以上", "以内", "件に制限")
    digits = "0123456789"
    return any(
        text[index + 1 :].lstrip(digits + ".").lstrip().startswith(units)
        for index, character in enumerate(text)
        if character in digits
    )


def rules(root, definitions=DEVELOPMENT_RULES, details=RULE_DETAILS):
    found = []
    names = set()
    metadata = rule_metadata(details)
    for index, (identifier, condition, checks) in enumerate(definitions, 1):
        if identifier != f"DEV-{index:03}" or not condition.strip() or not checks:
            raise ValueError(f"{identifier}: 固定IDの欠落または空の条件があります")
        if identifier not in metadata:
            raise ValueError(f"{identifier}: 開発ルールの掲載情報がありません")
        category, title, scope, reason, numeric = metadata.pop(identifier)
        name = unicodedata.normalize("NFC", title)
        if (
            not any(character.isalpha() for character in name)
            or name.upper().startswith("DEV-")
            or name.startswith(".")
            or not name[-1:].strip()
            or name != name.strip()
            or name.endswith((".", "。"))
            or len(name.encode("utf-8")) > 252
            or any(ord(character) < 32 or character in '<>:"/\\|?*' for character in name)
        ):
            raise ValueError(f"{identifier}: あるべき状態をファイル名に使える条件で指定してください")
        if name.endswith(("検出する", "検査する", "照合する", "確認する", "確かめる", "調べる")):
            raise ValueError(f"{identifier}: 規則名には検査手段でなく守る条件を指定してください")
        if name.casefold() in names:
            raise ValueError(f"{identifier}: ファイル名が重複しています: {name}")
        names.add(name.casefold())
        path = DIRECTORY / category / f"{name}.md"
        if numeric is None and (
            identifier in RULES_WITH_CONFIGURED_NUMBERS
            or mentions_numeric_limit(name)
            or mentions_numeric_limit(condition)
        ):
            raise ValueError(f"{identifier}: 数値の根拠を指定してください")
        if len(set(checks)) != len(checks):
            raise ValueError(f"{path}: 同じ検査が重複しています")
        for check in checks:
            file, sep, function = check.partition("::")
            if (
                file.startswith("-")
                or not sep
                or not function.startswith("test_")
                or not function.isidentifier()
                or Path(file).is_absolute()
                or ".." in Path(file).parts
                or not (root / file).is_file()
            ):
                raise ValueError(f"{path}: pytestのファイルと関数を指定してください: {check}")
        found.append(Rule(identifier, path, condition, checks, category, name, scope, reason, numeric))
    if not found:
        raise ValueError("開発要件の固定IDに欠落があります")
    if metadata:
        raise ValueError(f"正本にない掲載情報があります: {sorted(metadata)}")
    return found


def rule_documents(items):
    main = DIRECTORY / "README.md"
    pages = {}
    index = [
        "# 開発ルール",
        "",
        "守る規則、対象、必要な理由を分野別に確認できます。判定ツールは各ルールに掲載します。",
        "",
    ]
    for category, label in RULE_CATEGORIES.items():
        group = [item for item in items if item.category == category]
        if not group:
            continue
        index.append(f"- [{label}]({category}/README.md)（{len(group)}件）")
        links = [f"# {label}の開発ルール", "", "[開発ルール一覧に戻る](../README.md)", ""]
        for item in group:
            links.append(f"- [`{item.identifier}` {item.title}]({quote(item.path.name)})")
            lines = [
                f"# {item.title}",
                "",
                f"ルールID：`{item.identifier}` · [分野：{label}](README.md)",
                "",
                "## 対象",
                "",
                item.scope,
                "",
                "## なぜ必要か",
                "",
                item.reason,
            ]
            if item.numeric:
                explanation, references = item.numeric
                lines.extend(["", "## 数値の根拠", "", explanation, ""])
                lines.extend(f"- [{label}]({url})" for label, url in references)
            lines.extend(["", "## 判定ツール", ""])
            if item.condition.removesuffix("。") != item.title:
                lines.extend([item.condition, ""])
            lines.extend(f"- `{check}`" for check in item.checks)
            pages[item.path] = "\n".join(lines) + "\n"
        pages[DIRECTORY / category / "README.md"] = "\n".join(links) + "\n"
    index.extend(["", "[完了の定義とCIの判定](../generated/dev-rules/definition-of-done.md)", ""])
    pages[main] = "\n".join(index)
    return pages


def rule_pages(root, items, *, write=False):
    expected = rule_documents(items)
    legacy = root / LEGACY_DIRECTORY
    if legacy.exists() and any(legacy.iterdir()):
        raise ValueError(f"{LEGACY_DIRECTORY}: 旧配置の開発要件は残せません")
    if (root / DIRECTORY).is_symlink():
        raise ValueError(f"{DIRECTORY}: 開発ルールのディレクトリは実体を配置してください")
    extra = {
        path.relative_to(root)
        for path in (root / DIRECTORY).rglob("*")
        if not path.is_dir() or path.is_symlink()
    } - expected.keys()
    if extra:
        raise ValueError(f"正本にない開発要件があります: {sorted(extra)}")
    for path, content in expected.items():
        page = root / path
        if write:
            if page.is_symlink():
                raise ValueError(f"{path}: シンボリックリンクには書き込めません")
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(content, encoding="utf-8")
        elif page.is_symlink() or not page.is_file() or page.read_bytes() != content.encode():
            raise ValueError(f"{path}: --write-pages で開発要件を再生成してください")
    return expected.keys()


def preserve_rule_ids(root, base, items):
    """ファイル名ではなく、比較元のPython正本に登録済みの固定IDを保護する。"""
    source = subprocess.check_output(["git", "ls-tree", base, "--", CANONICAL_SOURCE], cwd=root)
    if not source:
        return
    previous = subprocess.check_output(["git", "show", f"{base}:{CANONICAL_SOURCE}"], cwd=root)
    assignments = (
        node.value
        for node in ast.parse(previous).body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "DEVELOPMENT_RULES" for target in node.targets
        )
    )
    (definitions,) = assignments
    missing = {identifier for identifier, _, _ in ast.literal_eval(definitions)} - {
        item.identifier for item in items
    }
    if missing:
        raise ValueError(f"登録済みの開発要件が消えています: {sorted(missing)}")


def summarize(items, xml, head):
    observed: dict[str, list[tuple[str, str]]] = {}
    targets: dict[str, int] = {}
    for case in ElementTree.parse(xml).iter("testcase"):
        name = case.attrib["name"]
        source = case.get("file") or case.attrib["classname"].replace(".", "/") + ".py"
        key = source + "::" + name.partition("[")[0]
        for prop in case.findall("properties/property[@name='対象件数']"):
            targets[key] = targets.get(key, 0) + int(prop.attrib["value"])
        state = next(
            (
                message
                for tag, message in (("failure", "失敗"), ("error", "エラー"), ("skipped", "未実行"))
                if case.find(tag) is not None
            ),
            "合格",
        )
        if state != "合格":
            detail = next(
                (
                    child.get("message", "").splitlines()
                    for child in case
                    if child.tag in {"failure", "error", "skipped"}
                ),
                [],
            )
            if detail:
                state += "：" + detail[0]
        observed.setdefault(key, []).append((name, state))
    lines = [
        "# 開発要件の判定結果",
        "",
        f"検証コミット　`{head}`",
        "",
        "各件数は今回実行したpytestのケース数です。",
    ]
    passed = True
    for item in items:
        lines.extend(["", f"## {item.identifier}　{item.title}", ""])
        for node in item.checks:
            cases = observed.get(node, [])
            failures = [f"{name}（{state}）" for name, state in cases if state != "合格"]
            ok = bool(cases) and not failures
            passed &= ok
            status = f"合格 {len(cases)} 件" if ok else "、".join(failures) or "未収集"
            if ok and targets.get(node) == 0:
                status = "適用対象なし"
            if node in targets:
                status += f"（検査対象 {targets[node]} 件）"
            lines.append(f"- `python -m pytest {shlex.quote(node)}` → {status}")
    return passed, "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evidence/dev-rule"))
    parser.add_argument("--base", help="すでに登録された固定IDを保護する比較元コミット")
    parser.add_argument(
        "--write-pages", action="store_true", help="Python正本から各開発要件の掲載版を生成する"
    )
    args = parser.parse_args()
    items = rules(ROOT)
    rule_pages(ROOT, items, write=args.write_pages)
    if args.write_pages:
        return 0
    if args.base:
        preserve_rule_ids(ROOT, args.base, items)
    nodes = list(dict.fromkeys(n for item in items for n in item.checks))
    args.output.mkdir(parents=True, exist_ok=True)
    xml = (args.output / "results.xml").resolve()
    xml.unlink(missing_ok=True)
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-o",
            "junit_family=legacy",
            *nodes,
            "--junitxml",
            str(xml),
        ],
        cwd=ROOT,
        check=False,
    )
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    passed, report = summarize(items, xml, head)
    (args.output / "results.md").write_text(report, encoding="utf-8")
    return run.returncode or int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
