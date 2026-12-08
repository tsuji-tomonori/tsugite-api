"""開発要件ごとの検査を実行し、観測した結果と再現コマンドを証跡にまとめる。"""

import argparse
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[3]
DIRECTORY = Path("dev-rule")


@dataclass(frozen=True)
class Rule:
    path: Path
    condition: str
    checks: tuple[str, ...]


def rules(root):
    found = []
    for path in sorted((root / DIRECTORY).glob("*.md")):
        title, _, body = path.read_text(encoding="utf-8").partition("\n")
        entries = body.strip().splitlines()
        if (
            not title.startswith("# ")
            or not title[2:].strip()
            or entries[:2] != ["## 判定ツール", ""]
            or not entries[2:]
            or any(not (line.startswith("- `") and line.endswith("`")) for line in entries[2:])
        ):
            raise ValueError(f"{path}: 完了条件と判定ツールの箇条書きを記載してください")
        checks = tuple(line[3:-1] for line in entries[2:])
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
        found.append(Rule(path.relative_to(root), title[2:], checks))
    if not found or [r.path.stem for r in found] != [f"DEV-{i:03}" for i in range(1, len(found) + 1)]:
        raise ValueError("開発要件の固定IDに欠落があります")
    return found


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
        lines.extend(["", f"## {item.path.stem}　{item.condition}", ""])
        for node in item.checks:
            cases = observed.get(node, [])
            failures = [f"{name}（{state}）" for name, state in cases if state != "合格"]
            ok = bool(cases) and not failures
            passed &= ok
            status = f"合格 {len(cases)} 件" if ok else "、".join(failures) or "未収集"
            if node in targets:
                status += f"（検査対象 {targets[node]} 件）"
            lines.append(f"- `python -m pytest {shlex.quote(node)}` → {status}")
    return passed, "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evidence/dev-rule"))
    parser.add_argument("--base", help="すでに登録された固定IDを保護する比較元コミット")
    args = parser.parse_args()
    items = rules(ROOT)
    if args.base:
        before = subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only", args.base, "--", DIRECTORY.as_posix()],
            cwd=ROOT,
            text=True,
        )
        missing = set(before.splitlines()) - {item.path.as_posix() for item in items}
        if missing:
            raise ValueError(f"登録済みの開発要件が消えています: {sorted(missing)}")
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
