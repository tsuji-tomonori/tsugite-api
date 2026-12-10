"""掲載する文書の生成元と、開発手順から参照するファイルの存在を検査する。"""

import re
import subprocess
from urllib.parse import unquote, urlsplit

from packages.tools.design.entrypoints import entrypoints, read_yaml
from packages.tools.design.requirements import ITEMS, read_requirement
from packages.tools.testing.dev_rules import DIRECTORY, rule_pages, rules

from .project import ROOT

AUTHORING = {
    "AGENTS.md",
    ".agents/skills/verify-tsugite-tests/SKILL.md",
    ".agents/skills/write-tsugite-pr/SKILL.md",
    ".github/pull_request_template.md",
    "docs/requirements/template.md",
}


def local_link_paths(content):
    """掲載するMarkdownのローカルリンクを、URLのエスケープを戻して列挙する。"""
    for href in re.findall(r"\]\(([^)\s]+)\)", content):
        url = urlsplit(href)
        if url.path and not url.scheme and not url.netloc:
            yield unquote(url.path)


def local_links(page):
    for target in local_link_paths(page.read_text(encoding="utf-8")):
        yield (page.parent / target).resolve()


def test_published_entrypoints_match_sources():
    """起動タスクや配備環境の入力を変更すると、掲載版の再生成が必要になる。"""
    for path, expected in entrypoints(ROOT).items():
        assert (ROOT / path).read_bytes() == expected.encode(), f"{path}: task docs:entrypoints"


def test_documents_have_sources():
    """要件原本と執筆用の指示を除き、公開文書には生成元と索引が必要である。"""
    published = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    markdown = {ROOT / p for p in published if p.lower().endswith(".md")}
    allowed = {ROOT / p for p in AUTHORING | {"README.md", "deploy/README.md"}}
    items = rules(ROOT)
    rule_paths = {ROOT / path for path in rule_pages(ROOT, items)}
    rule_documents = {ROOT / item.path for item in items}
    main_index = ROOT / DIRECTORY / "README.md"
    links = [
        path
        for path in local_links(ROOT / "docs/generated/dev-rules/definition-of-done.md")
        if path.is_relative_to(ROOT / DIRECTORY)
    ]
    assert len(links) == len(items) + 1 and set(links) == rule_documents | {main_index}, (
        "開発ルールの索引が正本と一致しません"
    )
    category_indexes = {path.parent / "README.md" for path in rule_documents}
    assert (
        list(local_links(main_index)).count(ROOT / "docs/generated/dev-rules/definition-of-done.md") == 1
    )
    assert {
        path for path in local_links(main_index) if path.is_relative_to(ROOT / DIRECTORY)
    } == category_indexes
    for index in category_indexes:
        local = list(local_links(index))
        expected = {path for path in rule_documents if path.parent == index.parent} | {main_index}
        assert len(local) == len(expected) and set(local) == expected, (
            f"{index}: 分野の索引が一致しません"
        )
    allowed.update(rule_paths)
    indexes = ("index.md", "glossary.md", "dev-rules.md", "decisions.md")
    allowed.update(ROOT / ITEMS.parent / name for name in indexes)
    generated = ROOT / "docs/generated"
    for index in ("README.md", "apis/README.md", "infra/README.md"):
        page = generated / index
        allowed.add(page)
        allowed.update(p for p in local_links(page) if p.is_relative_to(generated))
    unknown = sorted(
        p.relative_to(ROOT) for p in markdown - allowed if not p.is_relative_to(ROOT / ITEMS)
    )
    assert not unknown, f"生成元のない文書があります: {unknown}"


def test_authoring_links_and_template():
    """執筆用のリンク・実行コマンドの参照先が存在し、要件のひな形を読み込める。"""
    tasks = read_yaml(ROOT / "Taskfile.yml")["tasks"]
    for path in AUTHORING | {"README.md", "deploy/README.md"}:
        source = (ROOT / path).read_text(encoding="utf-8")
        for task in re.findall(r"(?<![\w-])task ([a-z][a-z0-9:-]*)", source):
            assert task in tasks, f"{path}: task {task}"
        for module in re.findall(r"python(?:3)? -m ([a-zA-Z_][\w.]*)", source):
            assert (ROOT / module.replace(".", "/")).with_suffix(".py").is_file(), f"{path}: {module}"
        for script in re.findall(r"python(?:3)? ([\w./-]+\.py)\b", source):
            assert (ROOT / script).is_file(), f"{path}: {script}"
        for target in local_links(ROOT / path):
            assert target.exists(), f"{path}: {target}"
    template = read_requirement(ROOT / ITEMS.parent / "template.md")
    assert template.identifier and template.actor


if __name__ == "__main__":
    test_published_entrypoints_match_sources()
    test_documents_have_sources()
    test_authoring_links_and_template()
