"""マニュアルの全手順に業務画面のE2Eを割り当て、ブラウザーでの追試結果と照合する。"""

import os
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from packages.frontend.src.web_app.content.guide_content import GUIDES
from packages.frontend.src.web_app.content.guide_features import FEATURES
from packages.frontend.src.web_app.content.guide_page_paths import page_filename
from packages.tools.design import guide_scope
from packages.tools.design.guide_operations import FEATURE_CASES, OPERATIONS
from packages.tools.design.guide_scope import guide_conditions, write_references
from packages.tools.design.requirement_model import REQUIREMENTS
from tests.architecture.core.project import ROOT
from tests.architecture.core.test_case_descriptions import case_functions
from tests.support.guide_page_modes import write_mode_variants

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


def check_page(step: str, page: str, route: str) -> None:
    """操作対象を一つだけ含み、手順に対応する業務画面を表示する静的な見本だけを採用する。"""
    assert '<html lang="ja">' in page and '<body class="guide-whole">' in page, step
    assert page.count('id="guide-target" data-guide-target=""') == 1, step
    assert "<script" not in page and page.endswith("</body></html>\n"), step
    screens = re.findall(r' data-screen="([^"]+)"', page)
    assert screens == [route], (step, route, screens)


def test_guide_example_requires_the_operated_screen():
    """同じボタンを含む記事への逆戻りや、別の権限の画面を混ぜた見本を配布前に拒む。"""
    page = (
        '<html lang="ja"><body class="guide-whole"><main data-screen="inventory">'
        '<button id="guide-target" data-guide-target="">APIを登録</button></main></body></html>\n'
    )
    check_page("publish-1", page, "inventory")
    for key, route, wrong in (
        ("publish-1", "inventory", "guide/"),
        ("publish-1", "inventory", 'guide/"><article data-screen="inventory'),
        ("logs-3", "logs", "audit-logs"),
    ):
        try:
            check_page(key, page.replace("inventory", wrong), route)
        except AssertionError as error:
            assert key in str(error)
        else:
            raise AssertionError(f"[guide-page-screen] {key} に別画面を採用しました")


def check_pages(folder: Path) -> None:
    """全手順の三つの表示版が、操作箇所と本文を変えない閲覧専用HTMLであることを確認する。"""
    from tests.support.video.plan import program

    routes = {shot.key: shot.route for shot in program()}
    # 全体表示は発行・詳細の遷移前を示し、停止と再開では記事内のプロジェクトと併せて部署の例も示す。
    routes.update(
        {
            "credential-4": "keys/create",
            "logs-3": "logs",
            "suspend-1": "departments/",
            "suspend-2": "departments/",
            "suspend-3": "departments/",
        }
    )
    steps = {
        f"{guide.id}-{number}" for guide in GUIDES for number in range(1, len(guide.walkthrough) + 1)
    }
    expected = {page_filename(step, mode) for step in steps for mode in ("auto", "light", "dark")}
    assert {path.name for path in folder.iterdir()} == expected
    for step in sorted(steps):
        auto = (folder / page_filename(step, "auto")).read_text(encoding="utf-8")
        check_page(step, auto, routes[step])
        for mode in ("light", "dark"):
            page = (folder / page_filename(step, mode)).read_text(encoding="utf-8")
            assert page == auto.replace('<html lang="ja">', f'<html lang="ja" data-mode="{mode}">', 1), (
                step
            )


def install_pages(source: Path) -> None:
    """検証した全体画面だけを今回のフロントエンド配布物へ加える。"""
    check_pages(source)
    shutil.copytree(source, ROOT / "packages/frontend/dist/guide-pages")


def test_video_workflows_cover_current_guide_and_scenes(monkeypatch):
    """全記事の手順・20業務・基準場面と要件の分類を照合し、無関係な試験や追加要件を混ぜない。"""
    import pytest

    from tests.support.demo_metadata import STEPS
    from tests.support.ui_scenes import JOURNEYS
    from tests.support.video import index
    from tests.support.video.plan import LINKED, SUBSTITUTIONS, program

    shots = program()
    points = {s.key: s for s in shots}
    assert len(points) == len(shots)
    assert STEPS.keys() <= points.keys()
    assert [(s.chapter, s.seconds) for s in shots if s.seconds is not None] == [
        (i, s.seconds) for i, j in enumerate(JOURNEYS, 1) for s in j.scenes
    ]
    assert len(JOURNEYS) == 20 and sum(len(j.scenes) for j in JOURNEYS) == 146
    assert len(set().union(*(j.requirements for j in JOURNEYS))) == 76
    assert points["publication-recovered"].node.endswith(SUBSTITUTIONS["publication-recovered"][0])
    assert {
        points[k].node
        for k in ("pending", "review-stock", "approve-stock", "reviewed-stock", "stock-result")
    } == {BROWSER + LINKED}
    assert [
        (points[k].chapter, points[k].role) for k in ("pending", "reviewed-stock", "stock-result")
    ] == [(4, "consumer"), (9, "provider"), (7, "consumer")]
    assert list(points).index("invoke-3") < list(points).index("invoke-5")
    assert points["invoke-3"].node == points["invoke-5"].node != points["invoke-4"].node
    assert {points[k].theme for k in ("mobile-search", "withdraw")} == {"dark"}
    assert points["mobile-search"].width == 390
    cuts = index.timeline(shots, {s.key: 4200 for s in reversed(shots)})
    refs = index.references(cuts)
    assert refs.keys() == {f"{r.identifier}/{ac.key}" for r in REQUIREMENTS for ac in r.conditions}
    for key, item in refs.items():
        if "outside" in item:
            assert item["outside"]
            continue
        assert item["tests"] and item["links"]
        for link in item["links"]:
            (point,) = (p for p in cuts[link["clip"]] if p["id"] == link["step"])
            assert point["start_ms"] == link["start_ms"]
            assert link["relation"] in ("同じ業務試験", "関連記事", "関連業務")
    entry = next(row for row in guide_conditions(GUIDES) if row[2])
    monkeypatch.setattr(
        index, "guide_conditions", lambda _: [(replace(entry[0], identifier="REQ-999"), *entry[1:])]
    )
    with pytest.raises(ValueError, match="未分類"):
        index.references(cuts)


def test_video_timeline_requires_every_frame_and_caption():
    """欠番・重複・実尺外の字幕を拒否し、通し版の開始位置を各編の実尺から求める。"""
    import pytest

    from tests.support.video.index import programs, timeline, timing, vtt
    from tests.support.video.plan import program

    shots = program()
    durations = {s.key: 4000 + n * 100 for n, s in enumerate(shots)}
    cuts = timeline(shots, durations)
    editions = programs(cuts, True)
    assert len(editions) == 26 and len(editions["all"]) == 20
    assert editions["all"][3:6] == ["04", "09", "07"] and set(editions["all"]) == cuts.keys()
    assert [len(editions[key]) for key in ("consumer", "provider", "leader", "auditor", "admin")] == [
        8,
        6,
        1,
        1,
        4,
    ]
    captions, chapters = timing(cuts, editions["all"], False)
    assert len(captions) == len(shots)
    assert chapters[1][0] == sum(durations[s.key] for s in shots if s.chapter == 1)
    assert captions[-1][1] == chapters[-1][1] == sum(durations.values())
    assert "00:00:04.000 --> 00:00:08.100" in vtt(captions, chapters[-1][1]).decode()
    with pytest.raises(ValueError, match="業務・字幕"):
        programs({"01": cuts["01"]}, True)
    for variant in (shots[1:], (*shots, shots[-1]), shots[::-1]):
        with pytest.raises(ValueError, match="業務・字幕"):
            timeline(variant, durations)
    with pytest.raises(ValueError, match="業務・字幕"):
        vtt(captions, chapters[-1][1] - 1)
    with pytest.raises(ValueError, match="業務・字幕"):
        vtt(captions[1:], chapters[-1][1])
    cuts["01"][1]["start_ms"] += 1
    try:
        timing(cuts, editions["all"], False)
    except ValueError:
        return
    raise AssertionError("[video-time] 映像内の空白を見落としました")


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
                write_mode_variants(Path(folder))
                install_pages(Path(folder))
    else:
        test_every_guide_step_has_an_operation_test()
        if missing := missing_passes(Path(sys.argv[1])):
            raise SystemExit("マニュアルの追試が成功していません\n" + "\n".join(sorted(missing)))
        pages = Path(sys.argv[1]).parent / "guide-pages"
        write_mode_variants(pages)
        check_pages(pages)
