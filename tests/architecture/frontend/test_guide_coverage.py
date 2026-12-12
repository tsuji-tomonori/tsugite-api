"""マニュアルの全手順に業務画面のE2Eを割り当て、ブラウザーでの追試結果と照合する。"""

import os
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from packages.frontend.src.web_app.content.guide_content import GUIDES
from packages.frontend.src.web_app.content.guide_features import FEATURES
from packages.tools.design import guide_scope
from packages.tools.design.guide_operations import FEATURE_CASES, OPERATIONS
from packages.tools.design.guide_scope import guide_conditions, write_references
from packages.tools.design.requirement_model import REQUIREMENTS
from tests.architecture.core.project import ROOT
from tests.architecture.core.test_case_descriptions import case_functions

BROWSER = "tests/e2e/browser/"
ARTICLE = "test_usage_guide.py::test_guide_walkthrough"
QUICK_START = "test_usage_guide.py::test_usage_guide"


def test_every_guide_step_has_an_operation_test():
    """記事や手順の追加、実操作テストの削除、手順番号の過不足を検出する。"""
    expected = {
        (guide.id, number) for guide in GUIDES for number in range(1, len(guide.walkthrough) + 1)
    }
    covered = {
        (key, number)
        for steps in OPERATIONS.values()
        for key, numbers in steps.items()
        for number in numbers
    }
    assert covered == expected
    for case in (*OPERATIONS, *FEATURE_CASES.values(), ARTICLE, QUICK_START):
        filename, name = case.split("::")
        assert name in {node.name for node in case_functions(ROOT / BROWSER / filename)}, case


def test_feature_guides_cover_their_acceptance_cases(tmp_path, monkeypatch):
    """各機能を実在する受入条件・業務E2E・記事・権限・手順・確認結果に結び付ける。"""
    conditions = {
        f"{req.identifier}/{condition.key}": req for req in REQUIREMENTS for condition in req.conditions
    }
    assert set(FEATURE_CASES) == set(FEATURES)
    articles = {guide.id for guide in GUIDES}
    for key, feature in FEATURES.items():
        assert feature.article in articles
        assert all(
            value.strip() for value in (feature.title, feature.role, feature.procedure, feature.result)
        )
        assert BROWSER + FEATURE_CASES[key] in conditions[key].acceptance, key

    from html import escape

    write_references(tmp_path)
    classified = list(guide_conditions(GUIDES))
    assert {f"{req.identifier}/{ac.key}" for req, ac, *_ in classified} == conditions.keys()
    for req, ac, article, kind, cases in classified:
        if article:
            html = (tmp_path / f"{article}.html").read_text()
            anchor = f"{req.identifier}-{ac.key}"
            assert html.count(f'id="{anchor}"') == 1
            block = html.partition(f'id="{anchor}"')[2].partition("</section>")[0]
            assert escape(ac.text.splitlines()[0].replace("**", "").replace("`", "")) in block
            assert cases and kind in {"条件別", "個別未確認"}
        elif (req.identifier, ac.key) == ("REQ-116", "AC-01"):
            assert kind.startswith("`/room-survey.html#instructions`")
            assert cases == ("tests/e2e/browser/test_room_survey.py::test_room_survey_export",)
        else:
            assert kind.startswith(("開発工程・配備", "操作ガイド対象外（"))
            assert not cases

    # 既存の案件から同じ要件内のテストを借りても、追加された条件まで成功に数えない。
    req = conditions["REQ-038/AC-02"]
    seed = next(ac for candidate, ac, _, kind, _ in classified if candidate == req and kind == "条件別")
    unrelated = conditions["REQ-009/AC-04"].conditions[-1].observations
    added = replace(seed, key="AC-99", observations=unrelated)
    extended = tuple(
        replace(item, conditions=(*item.conditions, added)) if item == req else item
        for item in REQUIREMENTS
    )
    monkeypatch.setattr(guide_scope, "REQUIREMENTS", extended)
    try:
        list(guide_conditions(GUIDES))
    except ValueError as error:
        assert str(error) == "REQ-038/AC-99: 条件別の業務画面試験が必要です"
    else:
        raise AssertionError("[guide-new-ac-needs-direct-proof] 新しい条件の追試が必要です")


def missing_passes(report: Path) -> set[str]:
    expected = {BROWSER + name for name in (*OPERATIONS, *FEATURE_CASES.values(), QUICK_START)}
    expected.update(f"{BROWSER}{ARTICLE}[{guide.id}]" for guide in GUIDES)
    expected.update(case for _, _, _, _, cases in guide_conditions(GUIDES) for case in cases)
    reported = {}
    for case in ElementTree.parse(report).iter("testcase"):
        identity = case.find("./properties/property[@name='nodeid']")
        if identity is None:
            continue
        node = identity.get("value", "")
        ok = all(case.find(status) is None for status in ("skipped", "failure", "error"))
        for name in {node, node.partition("[")[0]}:
            reported[name] = ok and reported.get(name, True)
    expected.difference_update(name for name, passed in reported.items() if passed)
    return expected


def test_incomplete_guide_evidence_is_rejected(tmp_path):
    """記事の成功だけでは実操作の代わりにならず、スキップ・失敗・エラー・未実行も成功に数えない。"""
    suite = ElementTree.Element("testsuite")
    for status, case_name in zip(("", "skipped", "failure", "error"), OPERATIONS, strict=False):
        case = ElementTree.SubElement(suite, "testcase")
        properties = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(properties, "property", name="nodeid", value=BROWSER + case_name)
        if status:
            ElementTree.SubElement(case, status)
    report = tmp_path / "browser.xml"
    ElementTree.ElementTree(suite).write(report)
    missing = missing_passes(report)
    passed, *others = OPERATIONS
    assert BROWSER + passed not in missing
    assert {BROWSER + name for name in others} <= missing
    assert {f"{BROWSER}{ARTICLE}[{guide.id}]" for guide in GUIDES} <= missing


def check_pages(folder: Path) -> None:
    """全手順に対応する閲覧用HTMLがあり、対象の操作箇所が記録されたことを確認する。"""
    expected = {
        f"{guide.id}-{number}.html"
        for guide in GUIDES
        for number in range(1, len(guide.walkthrough) + 1)
    }
    assert {path.name for path in folder.iterdir()} == expected
    for name in sorted(expected):
        page = (folder / name).read_text(encoding="utf-8")
        assert '<body class="guide-whole">' in page and 'data-guide-target=""' in page, name
        assert "<script" not in page and page.endswith("</body></html>\n"), name


def install_pages(source: Path) -> None:
    """検証した全体画面だけを今回のフロントエンド配布物へ加える。"""
    check_pages(source)
    shutil.copytree(source, ROOT / "packages/frontend/dist/guide-pages")


if __name__ == "__main__":
    if sys.argv[1] == "--install":
        if source := os.environ.get("TSUGITE_VERIFIED_GUIDE_PAGES"):
            install_pages(Path(source))
        else:
            with TemporaryDirectory() as folder:
                subprocess.run(
                    [sys.executable, "-m", "pytest", "-q", *(BROWSER + case for case in OPERATIONS)],
                    env={**os.environ, "TSUGITE_GUIDE_PAGES": folder},
                    check=True,
                )
                install_pages(Path(folder))
    else:
        check_pages(Path(sys.argv[1]).parent / "guide-pages")
        test_every_guide_step_has_an_operation_test()
        if missing := missing_passes(Path(sys.argv[1])):
            raise SystemExit("マニュアルの追試が成功していません\n" + "\n".join(sorted(missing)))
