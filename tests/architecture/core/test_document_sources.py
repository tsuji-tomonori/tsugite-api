"""掲載する文書の生成元と、開発手順から参照するファイルの存在を検査する。"""

import re
import subprocess
from urllib.parse import unquote, urlsplit

from packages.tools.design.entrypoints import entrypoints
from packages.tools.design.requirements import ITEMS, read_requirement

from .project import ROOT

AUTHORING = {
    "AGENTS.md",
    ".agents/skills/verify-tsugite-tests/SKILL.md",
    ".agents/skills/write-tsugite-pr/SKILL.md",
    ".github/pull_request_template.md",
    "docs/requirements/template.md",
}


def local_links(page):
    for href in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
        url = urlsplit(href)
        if url.path and not url.scheme and not url.netloc:
            yield (page.parent / unquote(url.path)).resolve()


def test_published_entrypoints_match_sources():
    """起動タスクや配備環境の入力を変更すると、掲載版の再生成が必要になる。"""
    for path, expected in entrypoints(ROOT).items():
        assert (ROOT / path).read_bytes() == expected.encode(), f"{path}: task docs:entrypoints"


def test_documents_have_sources():
    """要件原本と執筆用の指示を除き、公開文書には生成元と索引が必要である。"""
    published = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    markdown = {ROOT / p for p in published if p.lower().endswith(".md")}
    allowed = {ROOT / p for p in AUTHORING | {"README.md", "deploy/README.md"}}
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
    """執筆用のリンク先が存在し、要件のひな形を本番と同じ規則で読み込める。"""
    for path in AUTHORING | {"README.md", "deploy/README.md"}:
        for target in local_links(ROOT / path):
            assert target.exists(), f"{path}: {target}"
    template = read_requirement(ROOT / ITEMS.parent / "template.md")
    assert template.identifier and template.actor


if __name__ == "__main__":
    test_published_entrypoints_match_sources()
    test_documents_have_sources()
    test_authoring_links_and_template()
