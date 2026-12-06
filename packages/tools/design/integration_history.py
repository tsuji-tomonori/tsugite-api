"""初回から第一親の統合差分を読み、変更された要件・条件・検査先をコミットごとに示す。"""

import argparse
import os
import subprocess
from functools import cache
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from packages.tools.design.requirements import requirement_id


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args]).decode("utf-8")


@cache
def conditions(blob: str) -> tuple[str, dict[str, str]]:
    body = git("cat-file", "blob", blob).replace("\r\n", "\n")
    section = body.partition("## 決めた方針\n")[2].partition("### 受入テスト")[0]
    clauses: dict[str, list[str]] = {}
    current = ""
    for line in section.splitlines(keepends=True):
        marker = line.rstrip("\n")
        if marker.startswith("<!-- AC-") and marker.endswith(" -->"):
            number = marker[8:-4]
            if number.isascii() and number.isdigit() and len(number) >= 2:
                current = f"AC-{number}"
                clauses[current] = []
                continue
        if current:
            clauses[current].append(line)
    return requirement_id(body), {key: "".join(lines) for key, lines in clauses.items()}


def changes(commit, parent):
    args = ["diff-tree", "--no-commit-id", "--raw", "--no-abbrev", "--no-renames", "-r", "-z"]
    data = git(*args, *([parent, commit] if parent else ["--root", commit])).split("\0")
    for metadata, path in zip(data[:-1:2], data[1::2], strict=True):
        _, _, previous, current, status = metadata.split()
        yield path, status, previous, current


def category(path):
    parts = PurePosixPath(path).parts
    if path.startswith("docs/requirements/items/") and path.endswith(".md"):
        return "要件原本"
    if path.endswith(".qnt") or path.startswith(("tests/formal/", "tests/recovery/")):
        return "形式仕様・再生"
    if "tests" in parts or "emulator_tests" in parts or parts[-1].startswith("test_"):
        return "試験"
    if path.startswith(".github/workflows/"):
        return "CI"
    if path.endswith(".py"):
        return "その他のPython"
    return "その他の資材"


def escape(value):
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "&#124;")


def render(head, repository):
    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        raise ValueError("初回コミットまでの履歴が必要です")
    records = git("log", "--first-parent", "--reverse", "--format=%H%x00%P%x00%s", head).splitlines()
    sections = []
    merges = 0
    direct = 0
    last = ""
    for record in records:
        sha, parents, subject = record.split("\0", 2)
        ancestry = parents.split()
        if (ancestry[0] if ancestry else "") != last:
            raise ValueError(f"第一親の連続性を確認できません: {sha}")
        title = escape(subject)
        if len(ancestry) > 1:
            merges += 1
            prefix = "Merge pull request #"
            number = subject.removeprefix(prefix).partition(" ")[0]
            if subject.startswith(prefix) and number.isascii() and number.isdigit():
                title = f"[PR #{number}]({repository}/pull/{number}) {title}"
        else:
            direct += 1
        sections.extend(
            [
                f"### [{sha[:12]}]({repository}/commit/{sha}) {title}",
                "",
                "| 差分 | 対象 | 変更ファイル | 本文・検証先が変わった受入条件 |",
                "| --- | --- | --- | --- |",
            ]
        )
        for path, status, old, new in changes(sha, last):
            kind = category(path)
            ref = last if status == "D" else sha
            link = f"[{escape(path)}]({repository}/blob/{ref}/{quote(path)})"
            observation = "—"
            if kind == "要件原本":
                before: dict[str, str] = {}
                after: dict[str, str] = {}
                old_id = new_id = ""
                if status != "A":
                    old_id, before = conditions(old)
                if status != "D":
                    new_id, after = conditions(new)
                changed = sorted(
                    key for key in before.keys() | after if before.get(key) != after.get(key)
                )
                identity = " → ".join(dict.fromkeys(filter(None, (old_id, new_id)))) or "REQ-ID導入前"
                if not before and not after:
                    observation = f"{identity}（AC-ID導入前または個別条件なし）"
                else:
                    observation = f"{identity}（{'、'.join(changed) or '条件本文・検証先に差分なし'}）"
            sections.append(f"| {status} | {kind} | {link} | {observation} |")
        sections.append("")
        last = sha
    return "\n".join(
        [
            "# 要件履歴の監査対象",
            "",
            f"対象先端 `{last}`。統合差分 {len(records)} 件（マージ {merges} 件、初回・直接 {direct} 件）。",
            "各行は第一親との差分。改名は旧パスの削除と新パスの追加で表示する。"
            "業務上の影響・検証の妥当性は要確認。実行結果は各変更のCI証跡で確認する。",
            "",
            *sections,
        ]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo = os.environ.get("GITHUB_REPOSITORY", "tsuji-tomonori/tsugite-api")
    report = render(args.head, f"https://github.com/{repo}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
