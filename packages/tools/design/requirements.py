"""要件のPython正本を検査し、閲覧用Markdownと索引を生成する。"""

import argparse
import json
import os
import re
import subprocess
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

if TYPE_CHECKING or __package__:
    from . import requirement_model, requirement_terms
    from .policies import policies
else:
    requirement_model = import_module("requirement_model")
    requirement_terms = import_module("requirement_terms")
    policies = import_module("policies").policies


ITEMS = Path("docs/requirements/items")
REPOSITORY_ITEMS = Path(__file__).resolve().parents[3] / ITEMS
SECTIONS = ("背景", "なぜ必要か", "決めた方針", "却下した方針")
TERM = re.compile(r"\*\*([^*\n]+)\*\*")
DEFINITION = re.compile(r"\*\*([^*\n]+)\*\*（([^（）\n]+)）")


@dataclass(frozen=True)
class Requirement:
    path: Path
    actor: str
    terms: set[str]
    body: str
    identifier: str = ""

    @property
    def title(self) -> str:
        return self.body.splitlines()[0].removeprefix("# ").replace("**", "")


def requirement_id(body: str) -> str:
    marker = re.fullmatch(r"<!-- (REQ-\d{3,}) -->", body.partition("\n")[2].partition("\n")[0])
    return marker[1] if marker else ""


def parse_requirement(path: Path, body: str) -> Requirement:
    """要件本文を検査して索引用の値へ変換する。"""
    heading, _, rest = body.partition("\n")
    title = heading.removeprefix("# ")
    identifier = requirement_id(body)
    if identifier:
        rest = rest.partition("\n")[2]
    if not heading.startswith("# ") or (not identifier and TERM.sub(r"\1", title) != path.stem):
        raise ValueError(f"{path}: 要件文をそのままファイル名にしてください")
    sentence = re.fullmatch(r"(.+?)は、(?:([^、]+?とき)、)?([^、]+?)できる", title)
    if title.startswith("品質目標　"):
        actor = "品質目標"
    elif sentence and TERM.fullmatch(sentence[1]) and TERM.search(sentence[3]):
        actor = sentence[1][2:-2]
    else:
        raise ValueError(f"{path}: 主体と操作、または品質目標を書いてください")
    sections = re.split(r"^## (.+)$", rest, flags=re.MULTILINE)
    if (
        sections[0].strip()
        or tuple(sections[1::2]) not in (SECTIONS, SECTIONS[:-1])
        or not all(section.strip() for section in sections[2::2])
        or re.search(r"^# ", rest, re.MULTILINE)
    ):
        raise ValueError(f"{path}: 4つの見出しとそれぞれの本文が必要です")
    return Requirement(path, actor, set(TERM.findall(title)), body, identifier)


def read_requirement(path: Path) -> Requirement:
    """外部入力または生成済みMarkdown一件を読み取る。"""
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"{path}: 通常のMarkdownファイルを置いてください")
    return parse_requirement(path, path.read_text(encoding="utf-8"))


def link(item: Requirement) -> str:
    subpath = (
        Path("dev-rules") / item.path.name
        if item.path.parent.name == "dev-rules"
        else Path(item.path.name)
    )
    return f"[{item.title}](items/{quote(subpath.as_posix())})"


def validate_vocabulary(vocabulary: dict, source: Path) -> dict:
    """Python正本または外部入力の語彙が一意で完全であることを確かめる。"""
    if not isinstance(vocabulary, dict) or not vocabulary:
        raise ValueError(f"{source}: 共通語彙が必要です")
    owners: dict[str, str] = {}
    for term, entry in vocabulary.items():
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("meaning"), str)
            or not entry["meaning"].strip()
        ):
            raise ValueError(f"{source}: {term} の定義が必要です")
        aliases = entry.get("aliases", [])
        if not isinstance(aliases, list):
            raise ValueError(f"{source}: {term} の別名は配列で指定してください")
        for spelling in [entry.get("english"), *aliases]:
            if not isinstance(spelling, str) or not re.fullmatch(
                r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", spelling
            ):
                raise ValueError(f"{source}: {term} の英語名が不正です")
            if spelling in owners:
                raise ValueError(
                    f"{source}: {spelling} が {owners[spelling]} と {term} で重複しています"
                )
            owners[spelling] = term
    return vocabulary


def read_vocabulary(path: Path) -> dict:
    """外部入力のJSON語彙を重複キーも含めて検査する。"""

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"{path}: {key} が重複しています")
            result[key] = value
        return result

    vocabulary = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    return validate_vocabulary(vocabulary, path)


def repository_items(source: Path, write: bool) -> list[Requirement]:
    """Python正本を読み、閲覧用Markdownの一致または再生成を行う。"""
    declarations = sorted(requirement_model.REQUIREMENTS, key=lambda item: item.path)
    paths = [item.path for item in declarations]
    if not paths or len(paths) != len(set(paths)):
        raise ValueError(f"{requirement_model.__file__}: 一意の要件パスが必要です")
    expected = {source / item.path: item.render() for item in declarations}
    actual = set(source.rglob("*.md"))
    if write:
        for obsolete_path in actual - expected.keys():
            obsolete_path.unlink()
        for path, body in expected.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8", newline="\n")
    else:
        if missing_paths := expected.keys() - actual:
            raise ValueError(f"{min(missing_paths)}: Pythonの要件正本から再生成してください")
        if obsolete_paths := actual - expected.keys():
            raise ValueError(f"{min(obsolete_paths)}: Pythonの要件正本に存在しません")
        for path, body in expected.items():
            if path.is_symlink() or not path.is_file() or path.read_text(encoding="utf-8") != body:
                raise ValueError(f"{path}: Pythonの要件正本から再生成してください")
    return [parse_requirement(source / item.path, item.render()) for item in declarations]


def generate(source: Path, output: Path, *, write_sources: bool = False) -> list[Requirement]:
    """要件を検査し、閲覧用の本文と索引を生成する。"""
    items = (
        repository_items(source, write_sources)
        if source.resolve() == REPOSITORY_ITEMS
        else [read_requirement(path) for path in sorted(source.rglob("*.md"))]
    )
    if not items or any(item.path.suffix != ".md" for item in items):
        raise ValueError(f"{source}: 要件を1件につき1つの.mdファイルで置いてください")

    registry = source.parent / "terms.json"
    if source.resolve() == REPOSITORY_ITEMS:
        vocabulary = validate_vocabulary(
            requirement_terms.VOCABULARY, Path(requirement_terms.__file__).resolve()
        )
    else:
        vocabulary = read_vocabulary(registry) if registry.is_file() else {}
    identifiers = set()
    definitions: dict[str, tuple[str, Requirement]] = {}
    groups: dict[str, list[Requirement]] = defaultdict(list)
    for item in items:
        if vocabulary and (not item.identifier or item.identifier in identifiers):
            raise ValueError(f"{item.path}: 一意の要件IDが必要です")
        identifiers.add(item.identifier)
        groups[item.actor].append(item)
        for term, english in re.findall(r"\*\*([^*\n]+)\*\*\s+`([a-z][a-z0-9_]*)`", item.body):
            if vocabulary.get(term, {}).get("english") != english:
                raise ValueError(
                    f"{item.path}: {term} の英語名 {english} がPython語彙正本と一致しません"
                )
        for term, meaning in DEFINITION.findall(item.body.partition("\n")[2]):
            if vocabulary:
                raise ValueError(f"{item.path}: {term} の定義はPython語彙正本に記載してください")
            if term in definitions:
                raise ValueError(f"{item.path}: {term} は {definitions[term][1].path} で定義済みです")
            definitions[term] = (meaning, item)
    for item in items:
        unknown = item.terms - definitions.keys() - vocabulary.keys()
        if unknown:
            raise ValueError(f"{item.path}: 未定義の共通語彙 {', '.join(sorted(unknown))}")

    index = [
        "# 要件一覧",
        "",
        "[用語一覧](glossary.md) · [設計判断](decisions.md)",
        "",
        f"全{len(items)}件。",
    ]
    decisions = [
        "# 設計判断",
        "",
        "[構成図とコンポーネント](../generated/infra/README.md)",
    ]
    for item in items:
        for decision in re.findall(r"^<!-- ADR (.+?) -->$", item.body, re.MULTILINE):
            reason = item.body.partition("## なぜ必要か\n")[2].partition("\n## ")[0].strip()
            excluded = item.body.partition("## 却下した方針\n")[2].partition("### 変更履歴")[0].strip()
            context = item.body.partition("## 背景\n")[2].partition("\n## ")[0]
            context = re.sub(r"<!-- ADR .+? -->", "", context).strip()
            decisions.extend(["", f"## {decision}", "", context, "", reason, "", link(item)])
            if excluded:
                decisions.extend(["", f"比較した案　{excluded}"])
    dev = ["# 開発規約", "", "[製品要件](index.md)"]
    index.extend(["", "[開発規約](dev-rules.md)"])
    for actor, group in sorted(groups.items()):
        target = dev if actor == "開発者" else index
        target.extend(["", f"## {actor}", ""])
        for item in sorted(group, key=lambda i: i.identifier):
            if item.identifier:
                target.extend([f"### {item.identifier}", ""])
            target.extend([link(item), ""])
    glossary = ["# 用語一覧", "", "[要件一覧](index.md)"]
    for term, entry in sorted(vocabulary.items()):
        glossary.extend(
            [
                "",
                f"## {term}",
                "",
                f"英語名　`{entry['english']}`",
                "",
                entry["meaning"],
            ]
        )
        if aliases := entry.get("aliases"):
            glossary.extend(["", "旧表記・別名　" + "、".join(f"`{alias}`" for alias in aliases)])
    for term, (meaning, item) in sorted(definitions.items()):
        glossary.extend(["", f"## {term}", "", meaning, "", f"定義元　{link(item)}"])

    copies = output / "items"
    copies.mkdir(parents=True, exist_ok=True)
    for old in copies.rglob("*.md"):
        if not (source / old.relative_to(copies)).exists():
            old.unlink()
    for item in items:
        copy = copies / item.path.relative_to(source)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(item.body, encoding="utf-8", newline="\n")
    for name, lines in (
        ("index.md", index),
        ("dev-rules.md", dev),
        ("decisions.md", decisions),
        ("glossary.md", glossary),
    ):
        (output / name).write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")
    return items


def check_feature(branch: str, base: str | None, items: list[Requirement]) -> None:
    if branch != "feat" and not branch.startswith("feat/"):
        return
    if not base:
        raise ValueError("featブランチの新規要件を検査するには --base が必要です")
    if any(item.identifier for item in items):
        ancestor = subprocess.check_output(["git", "merge-base", base, "HEAD"], text=True).strip()
        previous = subprocess.run(
            [
                "git",
                "grep",
                "-h",
                "-E",
                "^<!-- (REQ|AC)-[0-9]+ -->",
                ancestor,
                "--",
                ITEMS.as_posix(),
            ],
            capture_output=True,
            encoding="utf-8",
        )
        if previous.returncode not in (0, 1):
            previous.check_returncode()
        conditions: dict[str, set[str]] = {}
        key = ""
        for marker in previous.stdout.splitlines():
            if marker.startswith("<!-- REQ-"):
                key = marker[5:-4]
                conditions[key] = set()
            elif key:
                conditions[key].add(marker)
        for item in items:
            markers = set(re.findall(r"^<!-- AC-\d+ -->$", item.body, re.MULTILINE))
            if item.identifier and (
                item.identifier not in conditions or markers - conditions[item.identifier]
            ):
                return
        raise ValueError("機能追加には新規要件または既存要件の新しい受入条件が必要です")
    paths = (
        subprocess.check_output(
            [
                "git",
                "diff",
                "--find-renames",
                "--find-copies-harder",
                "--diff-filter=A",
                "--name-only",
                "-z",
                f"{base}...HEAD",
                "--",
            ]
        )
        .decode("utf-8")
        .split("\0")
    )
    if set(paths).intersection(item.path.as_posix() for item in items):
        return
    raise ValueError("機能追加には新規要件または既存要件の新しい受入条件が必要です")


def stable_requirement_ids(bodies: Iterable[str]) -> dict[str, set[str]]:
    """文書名・本文・検証種別でなく、既存の要件と方針のIDだけを集める。"""
    roster: dict[str, set[str]] = {}
    for body in bodies:
        if identifier := requirement_id(body):
            if identifier in roster:
                raise ValueError(f"{identifier}: 要件IDが重複しています")
            roster[identifier] = {condition.key for condition in policies(body) if condition.key}
    return roster


def base_requirement_ids(base: str) -> dict[str, set[str]]:
    """対象ブランチとの分岐点にコミットされた、現行正本と同形式の掲載版を読む。"""

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], encoding="utf-8")

    ancestor = git("merge-base", base, "HEAD").strip()
    paths = git("ls-tree", "-r", "-z", "--name-only", ancestor, "--", ITEMS.as_posix())
    return stable_requirement_ids(
        git("cat-file", "blob", f"{ancestor}:{path}")
        for path in paths.split("\0")
        if path.endswith(".md")
    )


def retirement_lines(body: str) -> Iterable[str]:
    """PR本文の地の文を読む。コード例や引用の中に書かれた廃止は申告として扱わない。"""
    fence = ""
    for line in body.splitlines():
        if marker := re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line):
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
            continue
        if not fence:
            yield line


def confirmed_retirements(
    before: dict[str, set[str]], after: dict[str, set[str]], body: str
) -> set[str]:
    """差分で消えた固定IDと、理由付きの廃止申告を一対一で照合する。"""
    removed = before.keys() - after.keys()
    removed |= {
        f"{identifier}/{condition}"
        for identifier in before.keys() & after.keys()
        for condition in before[identifier] - after[identifier]
    }
    lines = list(retirement_lines(body))
    declared = set()
    for line in lines:
        if not line.startswith("要件廃止："):
            continue
        entry = re.fullmatch(r"要件廃止：(REQ-[0-9]{3,}(?:/AC-[0-9]{2,})?)[ \t]+(\S.*)", line)
        if not entry:
            raise ValueError("要件廃止：の後に対象の固定IDと理由を記載してください")
        identifier = entry[1]
        if identifier in declared:
            raise ValueError(f"{identifier}: 廃止申告が重複しています")
        declared.add(identifier)
    if missing := removed - declared:
        raise ValueError(
            f"{'、'.join(sorted(missing))}: 固定IDを維持するか、廃止対象と理由を申告してください"
        )
    if surplus := declared - removed:
        raise ValueError(f"{'、'.join(sorted(surplus))}: このPRの廃止対象外です")
    if declared and "要件への影響：機能廃止" not in lines:
        raise ValueError("要件廃止には「要件への影響：機能廃止」を明記してください")
    return declared


def check_maintenance(branch: str, base: str, items: list[Requirement], title: str, body: str) -> None:
    """PR差分に含まれる機能追加と要件原本の変更理由を検査する。"""

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], encoding="utf-8")

    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    subjects = git("log", "--no-merges", "--format=%s", f"{base}..HEAD").splitlines()
    signal = re.compile(r"^feat(?:ure)?(?:\([^()]+\))?!?[:：]", re.IGNORECASE)
    feature = (
        branch.split("/")[0].lower() in {"feat", "feature"}
        or any(signal.match(line.lstrip("-* ")) for line in [title, *subjects, *body.splitlines()])
        or "要件への影響：機能追加" in body.splitlines()
    )
    if feature:
        check_feature("feat", base, items)

    retirements = confirmed_retirements(
        base_requirement_ids(base), stable_requirement_ids(item.body for item in items), body
    )
    diff = f"{base}...HEAD"
    changed = set(git("diff", "--no-renames", "--name-only", "-z", diff, "--").split("\0"))
    updated = [item for item in items if item.path.as_posix() in changed]
    runtime = any(
        (path.startswith("packages/") and ("/src/" in path or "/public/" in path))
        or path.startswith(("packages/database/migrations/", "deploy/config/"))
        or path == "packages/database/alembic.ini"
        for path in changed
    )
    if (
        runtime
        and not updated
        and not retirements
        and not any(
            line.removeprefix("要件への影響なし：").strip()
            for line in body.splitlines()
            if line.startswith("要件への影響なし：")
        )
    ):
        raise ValueError(
            "実装を変更した場合は要件原本を更新するか、PR本文に「要件への影響なし：理由」を記載してください"
        )

    for item in updated:
        history = item.body.partition("\n### 変更履歴\n")[2].splitlines()
        added = {
            line[1:]
            for line in git(
                "diff", "--no-ext-diff", "--unified=0", diff, "--", item.path.as_posix()
            ).splitlines()
            if line.startswith("+- ")
        }
        for line in history:
            if line in added and re.fullmatch(r"- [0-9]{4}-[0-9]{2}-[0-9]{2} \S.*", line):
                date.fromisoformat(line[2:12])
                break
        else:
            raise ValueError(f"{item.path}: 「### 変更履歴」に日付と今回の変更理由を追記してください")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--branch", default="")
    parser.add_argument("--base")
    args = parser.parse_args()
    try:
        items = generate(
            ITEMS,
            Path("artifacts/requirements"),
            write_sources=not args.branch,
        )
        for name in ("index.md", "glossary.md", "dev-rules.md", "decisions.md"):
            artifact = Path("artifacts/requirements") / name
            published = ITEMS.parent / name
            if args.branch and (
                not published.exists() or published.read_bytes() != artifact.read_bytes()
            ):
                raise ValueError(f"{published}: 要件一覧を再生成してください")
            if not args.branch:
                published.write_bytes(artifact.read_bytes())
        if args.base:
            check_maintenance(
                args.branch,
                args.base,
                items,
                os.environ.get("PR_TITLE", ""),
                os.environ.get("PR_BODY", ""),
            )
        else:
            check_feature(args.branch, args.base, items)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(f"要件{len(items)}件から要件一覧と用語一覧を生成しました")


if __name__ == "__main__":
    main()
