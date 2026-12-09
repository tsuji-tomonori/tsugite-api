"""本文の定義を一度だけ掲載し、両方の一覧から日本語名の要件を開ける。"""

from dataclasses import replace
from subprocess import check_output
from urllib.parse import unquote

import pytest

from packages.tools.design import requirements
from packages.tools.design.policies import Observation, Policy
from packages.tools.design.requirement_model import REQUIREMENTS, RequirementSource
from packages.tools.design.requirements import ITEMS, check_feature, generate, read_vocabulary

FIRST = "**利用者**は、**商品**を探すとき、**検索**できる"
SECOND = "**利用者**は、**商品**を選ぶとき、**検索**できる"
DEFINITIONS = "**利用者**（使う人）が**商品**（利用するAPI）を**検索**（候補を探す操作）する。"


def write_item(folder, title=FIRST, background=DEFINITIONS):
    path = folder / (title.replace("**", "") + ".md")
    path.write_text(
        f"# {title}\n\n## 背景\n\n{background}\n\n## なぜ必要か\n\n用途で探すため。\n\n"
        "## 決めた方針\n\n公開範囲で検索する。\n\n## 却下した方針\n\n却下の記録なし。\n",
        encoding="utf-8",
    )
    return path


def test_indexes_follow_sources(tmp_path):
    """本文の定義を一度だけ掲載し、両方の一覧から日本語名の要件を開ける。"""
    source = tmp_path / "items"
    source.mkdir()
    first = write_item(source)
    second = write_item(source, SECOND, "既存の商品を使う。")
    output = tmp_path / "output"
    generate(source, output)
    index = unquote((output / "index.md").read_text(encoding="utf-8"))
    glossary = unquote((output / "glossary.md").read_text(encoding="utf-8"))
    assert all(f"](items/{p.name})" in index for p in [first, second])
    assert glossary.count("## 商品\n") == 1
    assert "利用するAPI" in glossary and f"](items/{first.name})" in glossary
    assert (output / "items" / first.name).read_text(encoding="utf-8") == first.read_text(
        encoding="utf-8"
    )
    second.unlink()
    generate(source, output)
    assert second.stem not in (output / "index.md").read_text(encoding="utf-8")
    assert not (output / "items" / second.name).exists()


def test_repository_markdown_follows_python_model(tmp_path, monkeypatch):
    """リポジトリの閲覧用MarkdownはPython正本から再生成し、直接編集を拒否する。"""
    source = tmp_path / "items"
    source.mkdir()
    declaration = RequirementSource(
        path="REQ-501.md",
        identifier="REQ-501",
        title=FIRST,
        background="既存の商品を使う。",
        purpose="用途で探すため。",
        conditions=(
            Policy(
                "AC-01",
                "公開範囲で検索する。",
                (Observation("実装検証", ("test_scope",), "公開範囲で照合する。"),),
            ),
        ),
        acceptance="- 受入テスト `tests/test_scope.py::test_scope`",
    )
    monkeypatch.setattr(requirements, "REPOSITORY_ITEMS", source.resolve())
    monkeypatch.setattr(requirements.requirement_model, "REQUIREMENTS", (declaration,))
    monkeypatch.setattr(
        requirements.requirement_terms,
        "VOCABULARY",
        {
            "利用者": {"meaning": "利用する人", "english": "consumer"},
            "商品": {"meaning": "利用するAPI", "english": "product"},
            "検索": {"meaning": "探す操作", "english": "search"},
        },
    )
    output = tmp_path / "output"
    generated = source / declaration.path
    generate(source, output, write_sources=True)
    assert generated.read_text(encoding="utf-8") == declaration.render()

    generated.write_text(declaration.render().replace("公開範囲", "全範囲"), encoding="utf-8")
    with pytest.raises(ValueError, match="Pythonの要件正本"):
        generate(source, output)
    generate(source, output, write_sources=True)
    (source / "不要.md").write_text(declaration.render(), encoding="utf-8")
    with pytest.raises(ValueError, match="Pythonの要件正本に存在しません"):
        generate(source, output)


def test_python_model_rejects_incomplete_declarations():
    """Python要件の出力先、固定ID、業務規則、観測点と検証先を宣言時に検査する。"""
    source = REQUIREMENTS[0]
    condition = source.conditions[0]
    for field in (
        {"identifier": "REQ-3"},
        {"path": "../outer.md"},
        {"path": "/outer.md"},
        {"path": "source.txt"},
    ):
        with pytest.raises(ValueError, match="要件IDと出力先"):
            replace(source, **field)
    for conditions in ((), (condition, condition)):
        with pytest.raises(ValueError, match="重複または欠落"):
            replace(source, conditions=conditions)
    for bad in (
        replace(condition, key="AC-1"),
        replace(condition, text=" "),
        replace(condition, observations=()),
    ):
        with pytest.raises(ValueError, match="固定ID・業務規則・検証先"):
            replace(source, conditions=(bad,))
    observation = condition.observations[0]
    for field in ({"method": "未分類"}, {"targets": ()}, {"expected": " "}):
        with pytest.raises(ValueError, match="観測点"):
            replace(observation, **field)


def test_undefined_term_in_condition_or_result_fails(tmp_path):
    """条件または操作で未定義の用語を使うと、その用語を示して失敗する。"""
    write_item(tmp_path, FIRST.replace("商品", "製品").replace("検索", "照会"))
    with pytest.raises(ValueError, match="未定義の共通語彙") as error:
        generate(tmp_path, tmp_path / "out")
    assert "製品" in str(error.value) and "照会" in str(error.value)


def test_vocabulary_rejects_ambiguous_or_missing_names(tmp_path):
    """標準名・別名の衝突と必須項目の欠落、同一キーの重複を検出する。"""
    import json

    path = tmp_path / "terms.json"
    valid = {"meaning": "掲載単位", "english": "asset", "aliases": ["product"]}
    for entry in [
        {"meaning": "別の概念", "english": "asset"},
        {"meaning": "別の概念", "english": "product"},
        {"meaning": "別の概念", "english": "item", "aliases": ["asset"]},
        {"meaning": "英語名がない"},
        {"english": "item"},
        {"meaning": "形式が異なる", "english": "bad-Name"},
        {"meaning": "別名が配列でない", "english": "item", "aliases": "alias"},
    ]:
        path.write_text(json.dumps({"商品": valid, "別概念": entry}), encoding="utf-8")
        with pytest.raises(ValueError, match="別概念|重複"):
            read_vocabulary(path)
    path.write_text('{"商品": {}, "商品": {}}', encoding="utf-8")
    with pytest.raises(ValueError, match="重複"):
        read_vocabulary(path)


def test_duplicate_definition_fails(tmp_path):
    """別々の要件で同じ用語を再定義すると失敗する。"""
    write_item(tmp_path)
    write_item(tmp_path, SECOND)
    with pytest.raises(ValueError, match="定義済み"):
        generate(tmp_path, tmp_path / "out")


def test_wrong_filename_and_empty_section_fail(tmp_path):
    """見出しと異なるファイル名と、理由が空欄の要件をそれぞれ拒否する。"""
    path = write_item(tmp_path)
    wrong = path.rename(tmp_path / "別名.md")
    with pytest.raises(ValueError, match="ファイル名"):
        generate(tmp_path, tmp_path / "out")
    wrong.rename(path)
    path.write_text(path.read_text(encoding="utf-8").replace("用途で探すため。", ""), encoding="utf-8")
    with pytest.raises(ValueError, match="4つの見出し"):
        generate(tmp_path, tmp_path / "out")


def test_feature_requires_added_requirement(tmp_path, monkeypatch):
    """実際のPR相当の差分で編集・改名・テンプレートを除外し、新規要件だけを受け付ける。"""
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return check_output(["git", "-c", "core.hooksPath=/dev/null", *args]).decode().strip()

    def commit():
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "test")

    git("init", "-q")
    ITEMS.mkdir(parents=True)
    original = write_item(ITEMS)
    commit()
    base = git("rev-parse", "HEAD")
    write_item(ITEMS, background=DEFINITIONS + "変更した。")
    (ITEMS.parent / "template.md").write_text("要件のひな形", encoding="utf-8")
    commit()
    output = tmp_path.parent / (tmp_path.name + "-output")
    items = generate(ITEMS, output)
    with pytest.raises(ValueError, match="新規"):
        check_feature("feat/catalog", base, items)
    check_feature("fix/catalog", base, items)

    original.unlink()
    write_item(ITEMS, SECOND)
    commit()
    with pytest.raises(ValueError, match="新規"):
        check_feature("feat/catalog", base, generate(ITEMS, output))

    write_item(ITEMS, FIRST.replace("探すとき", "比較するとき"), "検索範囲を指定する。")
    commit()
    check_feature("feat/catalog", base, generate(ITEMS, output))


def test_stable_requirement_and_development_indexes(tmp_path):
    """表題を直しても要件IDで索引を開け、開発規約と品質目標を別の一覧から参照できる。"""
    import json

    items = tmp_path / "items"
    rules = items / "dev-rules"
    rules.mkdir(parents=True)
    terms = {
        "開発者": {"meaning": "開発する人", "english": "developer"},
        "検索": {"meaning": "探す操作", "english": "search", "aliases": ["lookup"]},
    }
    (tmp_path / "terms.json").write_text(json.dumps(terms), encoding="utf-8")
    first = write_item(rules, "**開発者**は、**検索**できる", "検索を支援する。")
    body = first.read_text(encoding="utf-8").replace("\n", "\n<!-- REQ-501 -->\n", 1)
    first.write_text(body, encoding="utf-8")
    goal = items / "REQ-502.md"
    goal.write_text(
        body.replace("REQ-501", "REQ-502").replace("**開発者**は、**検索**できる", "品質目標　応答時間"),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    generate(items, out)
    glossary = (out / "glossary.md").read_text(encoding="utf-8")
    assert "英語名　`search`" in glossary and "旧表記・別名　`lookup`" in glossary
    first.write_text(
        body.replace("検索を支援する。", "**検索** `lookup` を支援する。"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="英語名 lookup"):
        generate(items, out)
    first.write_text(body, encoding="utf-8")
    assert "REQ-501" not in (out / "index.md").read_text(encoding="utf-8")
    assert "REQ-502" in (out / "index.md").read_text(encoding="utf-8")
    assert "items/dev-rules/" in (out / "dev-rules.md").read_text(encoding="utf-8")
    first.write_text(body.replace("**検索**できる", "結果を**検索**できる"), encoding="utf-8")
    generate(items, out)
    assert "### REQ-501" in (out / "dev-rules.md").read_text(encoding="utf-8")
    goal.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match="一意の要件ID"):
        generate(items, out)


def test_existing_requirement_can_add_an_acceptance_condition(tmp_path, monkeypatch):
    """既存の要件IDで受入条件を増やすと機能追加を記録でき、同じ条件の移動だけでは通らない。"""
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return check_output(["git", "-c", "core.hooksPath=/dev/null", *args], encoding="utf-8").strip()

    def commit():
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "test")

    git("init", "-q")
    ITEMS.mkdir(parents=True)
    path = write_item(ITEMS)
    first = path.read_text(encoding="utf-8").replace("\n", "\n<!-- REQ-001 -->\n", 1)
    first = first.replace("公開範囲で検索する。", "<!-- AC-01 -->\n公開範囲で検索する。")
    path.write_text(first, encoding="utf-8")
    commit()
    base = git("rev-parse", "HEAD")
    out = tmp_path / "out"
    path = path.rename(ITEMS / "REQ-001.md")
    commit()
    with pytest.raises(ValueError, match="新しい受入条件"):
        check_feature("feat/search", base, generate(ITEMS, out))
    second = first.replace(
        "## 却下した方針", "<!-- AC-02 -->\n検索結果を並べ替える。\n\n## 却下した方針"
    )
    path.write_text(second, encoding="utf-8")
    commit()
    check_feature("feat/search", base, generate(ITEMS, out))


def test_source_inventory_rejects_missing_duplicate_and_obsolete_paths(tmp_path, monkeypatch):
    """再生成の前後で欠落・余分・重複を区別し、有効な閲覧版だけを残す。"""
    decl = REQUIREMENTS[0]
    source = tmp_path / "items"
    source.mkdir()
    monkeypatch.setattr(requirements.requirement_model, "REQUIREMENTS", (decl, decl))
    with pytest.raises(ValueError, match="一意"):
        requirements.repository_items(source, False)
    monkeypatch.setattr(requirements.requirement_model, "REQUIREMENTS", (decl,))
    with pytest.raises(ValueError, match="再生成"):
        requirements.repository_items(source, False)
    stale = source / "消滅.md"
    stale.write_text("古い版")
    requirements.repository_items(source, True)
    assert not stale.exists()
    checked = requirements.repository_items(source, False)
    assert [item.identifier for item in checked] == [decl.identifier]
    with pytest.raises(ValueError, match="通常のMarkdown"):
        requirements.read_requirement(stale)
