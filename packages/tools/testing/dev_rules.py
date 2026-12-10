"""開発要件ごとの検査を実行し、観測した結果と再現コマンドを証跡にまとめる。"""

import argparse
import ast
import shlex
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from packages.tools.design.development_rules import DEVELOPMENT_RULES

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


def rules(root, definitions=DEVELOPMENT_RULES):
    found = []
    names = set()
    for index, (identifier, condition, checks) in enumerate(definitions, 1):
        if identifier != f"DEV-{index:03}" or not condition.strip() or not checks:
            raise ValueError(f"{identifier}: 固定IDの欠落または空の条件があります")
        name = unicodedata.normalize("NFC", condition.removesuffix("。"))
        if (
            not any(character.isalpha() for character in name)
            or name.upper().startswith("DEV-")
            or name.startswith(".")
            or not name[-1:].strip()
            or name.endswith(".")
            or len(name.encode("utf-8")) > 252
            or any(ord(character) < 32 or character in '<>:"/\\|?*' for character in name)
        ):
            raise ValueError(f"{identifier}: あるべき状態をファイル名に使える条件で指定してください")
        if name.casefold() in names:
            raise ValueError(f"{identifier}: ファイル名が重複しています: {name}")
        names.add(name.casefold())
        path = DIRECTORY / f"{name}.md"
        if len(set(checks)) != len(checks):
            raise ValueError(f"{path}: 同じ検査が重複しています")
        for check in checks:
            file, sep, name = check.partition("::")
            if (
                file.startswith("-")
                or not sep
                or not name.startswith("test_")
                or not name.isidentifier()
                or Path(file).is_absolute()
                or ".." in Path(file).parts
                or not (root / file).is_file()
            ):
                raise ValueError(f"{path}: pytestのファイルと関数を指定してください: {check}")
        found.append(Rule(identifier, path, condition, checks))
    if not found:
        raise ValueError("開発要件の固定IDに欠落があります")
    return found


def rule_pages(root, items, *, write=False):
    expected = {item.path for item in items}
    legacy = root / LEGACY_DIRECTORY
    if legacy.exists() and any(legacy.iterdir()):
        raise ValueError(f"{LEGACY_DIRECTORY}: 旧配置の開発要件は残せません")
    extra = {
        path.relative_to(root)
        for path in (root / DIRECTORY).rglob("*")
        if not path.is_dir() or path.is_symlink()
    } - expected
    if extra:
        raise ValueError(f"正本にない開発要件があります: {sorted(extra)}")
    for item in items:
        page = root / item.path
        content = f"# {item.condition}\n\nルールID：`{item.identifier}`\n\n## 判定ツール\n\n" + "".join(
            f"- `{n}`\n" for n in item.checks
        )
        if write:
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(content, encoding="utf-8")
        elif page.is_symlink() or not page.is_file() or page.read_bytes() != content.encode():
            raise ValueError(f"{item.path}: --write-pages で開発要件を再生成してください")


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
        lines.extend(["", f"## {item.identifier}　{item.condition}", ""])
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
