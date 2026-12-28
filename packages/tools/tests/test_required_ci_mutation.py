"""ミューテーション検証を小さなテスト対象で動かし、実行前後の結果を照合する。"""

import sys

import pytest

from packages.tools.testing import mutation_test


@pytest.mark.parametrize(
    ("assertion", "status"),
    [
        pytest.param(
            "assert enabled",
            0,
            id="killed",
            marks=pytest.mark.case_detail("値の変化で対象のテストが失敗すれば検出する"),
        ),
        pytest.param(
            "assert isinstance(enabled, bool)",
            1,
            id="survived",
            marks=pytest.mark.case_detail("変更後も成功するテストを検出に含めない"),
        ),
        pytest.param(
            "assert not enabled",
            1,
            id="baseline-fails",
            marks=pytest.mark.case_detail("元の実装で失敗するテストを検出に含めない"),
        ),
        pytest.param(
            "pytest.skip('対象外')",
            1,
            id="skip",
            marks=pytest.mark.case_detail("スキップを変異の検出に含めない"),
        ),
    ],
)
def test_local_mutation_compares_target_before_and_after(monkeypatch, assertion, status):
    """同じ単体テストが元の実装で成功し変異で失敗した場合だけ検出に数える。"""
    mutant = mutation_test.Mutation("tools", "値の変更", "feature.py", "True", "False", "test_flag.py")

    def copy_fixture(workspace):
        (workspace / "feature.py").write_text("enabled = True\n")
        (workspace / "test_flag.py").write_text(
            f"import pytest\nfrom feature import enabled\n\ndef test_enabled():\n    {assertion}\n"
        )

    monkeypatch.setattr(mutation_test, "copy_sources", copy_fixture)
    monkeypatch.setattr(mutation_test, "MUTATIONS", (mutant,))
    monkeypatch.setattr(sys, "argv", ["mutation_test", "--layer", "tools"])
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    assert mutation_test.main() == status


def test_catalogue_diff_selects_only_affected_layers():
    """定義だけの差分を層単位で合算し、共通処理や動的定義の変更は全層に戻す。"""
    catalog = "packages/tools/testing/mutations/infra.py"
    first = 'Mutation("infra", "タグ", "source", "before", "after", "test")'
    second = first.replace("infra", "frontend").replace("タグ", "画面")
    old = f"MUTATIONS = ({first}, {second},)\n"
    for current, expected in [
        (old.replace("タグ", "タグ名", 1), {"infra"}),
        (old.replace(first, first + ", " + first.replace("infra", "model")), {"model"}),
        (old.replace(first, first.replace("infra", "frontend")), {"frontend"}),
        (old.replace(first + ", ", ""), set()),
        (old.replace(first, first + ", " + first.replace("タグ", "別名")), {"infra"}),
        (old + "# 説明\n", set()),
        (old + "run()\n", None),
        (old.replace(first, "make_case()"), None),
    ]:
        selected = mutation_test.catalog_changes(old, current)
        assert selected == expected
        layers = mutation_test.changed_layers({catalog, "packages/model/src/inference.py"}, selected)
        if selected is None:
            assert layers == {entry.layer for entry in mutation_test.MUTATIONS}
        else:
            assert layers == selected | mutation_test.changed_layers({"packages/model/src/inference.py"})


def test_mutation_targets_match_current_sources():
    """手順名などの変更後も、各変異の置換元が対象ファイルに一つだけ存在する。"""
    for case in mutation_test.MUTATIONS:
        source = (mutation_test.ROOT / case.source).read_text(encoding="utf-8")
        assert source.count(case.before) == 1, f"{case.source}: {case.name}"


def test_parallel_groups_cover_each_selected_case_once():
    """選んだ論理層の全ケースを、重複・欠落なしで既定の最大8組へ割り当てる。"""
    from collections import Counter

    cases = mutation_test.MUTATIONS
    all_layers = {entry.layer for entry in cases}
    assert mutation_test.parallel_groups(set()) == []
    for layers in ({"infra", "frontend"}, {"manual-e2e"}, all_layers):
        groups = mutation_test.parallel_groups(layers)
        assert 0 < len(groups) <= 8
        planned = [case for group in groups for part in group for case in mutation_test.work_cases(part)]
        assert Counter(planned) == Counter(case for case in cases if case.layer in layers), (
            "[mutation-groups-cover-all-cases]"
        )
        assert groups == mutation_test.parallel_groups(set(reversed(sorted(layers))))
        if "manual-e2e" in layers:
            manual_parts = [part for group in groups for part in group if part.startswith("manual-e2e~")]
            assert len(manual_parts) >= 5, "[mutation-manual-e2e-split]"
            maximum = (sum(case.layer == "manual-e2e" for case in cases) + 4) // 5
            assert all(len(mutation_test.work_cases(part)) <= maximum for part in manual_parts)
        if layers == {"manual-e2e"}:
            assert len(groups) > 1
            assert all(part.startswith("manual-e2e~") for group in groups for part in group)
    for invalid in ("missing", "manual-e2e~0~8", "manual-e2e~9~8", "manual-e2e~1~999"):
        with pytest.raises(ValueError, match="変異の"):
            mutation_test.work_cases(invalid)


def test_mutation_work_argument_keeps_exact_baselines(monkeypatch, capsys):
    """ワークフローの分割指定を使い、その範囲の正例と変異だけを実行する。"""
    from subprocess import CompletedProcess
    from xml.etree.ElementTree import Element

    cases = tuple(
        mutation_test.Mutation("tools", label, label + ".py", "True", "False", label + "_test.py")
        for label in ("left", "right")
    )

    def copy_fixture(workspace):
        for case in cases:
            (workspace / case.source).write_text("enabled = True\n")

    def try_fixture(workspace, target):
        assert target == "right_test.py", "[mutation-work-matches-shard]"
        value = (workspace / "right.py").read_text()
        row = Element("testcase")
        if "False" in value:
            row.append(Element("failure"))
        return CompletedProcess([], int("False" in value), "", ""), [row]

    monkeypatch.setattr(mutation_test, "MUTATIONS", cases)
    monkeypatch.setattr(mutation_test, "copy_sources", copy_fixture)
    monkeypatch.setattr(mutation_test, "run_test", try_fixture)
    monkeypatch.setattr(sys, "argv", ["mutation_test", "--work", "tools~2~2"])
    assert mutation_test.main() == 0
    output = capsys.readouterr().out
    assert "検出: tools / right" in output and "left" not in output and "1/1" in output


def test_mutation_workflow_fails_if_any_part_fails(tmp_path, monkeypatch):
    """一つの分割が失敗しても残りを実行し、全体を失敗にする。空の割当も成功にしない。"""
    import os
    from subprocess import run

    import yaml

    root = mutation_test.ROOT
    jobs = yaml.load((root / ".github/workflows/mutation.yml").read_text(), Loader=yaml.BaseLoader)[
        "jobs"
    ]
    steps = jobs["mutate"]["steps"]
    command = next(step["run"] for step in steps if step.get("name") == "変異前後の対象テストを比較")
    task = tmp_path / "task"
    task.write_text(
        r"""#!/usr/bin/env bash
[[ "$3" == "--work" ]] || exit 99
printf "%s\n" "$4"
[[ "$4" != "tools~1~2" ]]
"""
    )
    task.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("LAYERS", '["tools~1~2","tools~2~2"]')
    result = run(["bash", "-c", command], cwd=tmp_path, check=False, capture_output=True, text=True)
    assert result.returncode == 1, "[mutation-work-failure-blocks-workflow]"
    assert result.stdout.splitlines() == ["tools~1~2", "tools~2~2"]
    assert sorted(p.name for p in (tmp_path / "mutation-results").iterdir()) == [
        "tools~1~2.log",
        "tools~2~2.log",
    ]
    monkeypatch.setenv("LAYERS", "[]")
    assert run(["bash", "-c", command], cwd=tmp_path, check=False).returncode != 0


def test_mutation_layer_selection_tracks_package_and_runner_changes():
    """変異の対象外のファイルでも同じ配布単位を検査し、実行器を変更した場合は全層を選ぶ。"""
    layers = mutation_test.changed_layers({"packages/frontend/src/web_app/new_view.py"})
    assert "frontend" in layers and "model" not in layers
    assert not mutation_test.changed_layers({"README.md"})
    assert mutation_test.changed_layers({".github/workflows/mutation.yml"}) == {
        m.layer for m in mutation_test.MUTATIONS
    }


def test_every_mutation_catalog_is_selected():
    """対象別の定義ファイルをすべて実行器に登録し、共通処理の変更では全層を検査する。"""
    root = mutation_test.ROOT
    catalogs = {
        path.relative_to(root).as_posix()
        for path in (root / "packages/tools/testing/mutations").glob("[!_]*.py")
    }
    assert catalogs == mutation_test.CATALOG_PATHS
    assert mutation_test.changed_layers({"packages/tools/testing/mutation_test.py"}, set()) == {
        case.layer for case in mutation_test.MUTATIONS
    }


def test_changed_catalog_layers_combines_files(tmp_path, monkeypatch):
    """複数の定義ファイルの変更を合算し、新規ファイルや動的な変更は全層で検証する。"""
    from subprocess import CompletedProcess

    names = {"a.py", "b.py"}
    template = 'MUTATIONS = (Mutation("LAYER", "旧名", "src", "a", "b", "test"),)'
    previous = {name: template.replace("LAYER", name[0]) for name in names}
    for name, source in previous.items():
        (tmp_path / name).write_text(source.replace("旧名", "新名"), encoding="utf-8")

    def show(command, *, capture_output):
        path = command[-1].partition(":")[2]
        return CompletedProcess(command, int(path not in previous), previous.get(path, "").encode())

    monkeypatch.setattr(mutation_test, "ROOT", tmp_path)
    monkeypatch.setattr(mutation_test, "CATALOG_PATHS", names)
    monkeypatch.setattr(mutation_test.subprocess, "run", show)
    assert mutation_test.changed_catalog_layers("base", names) == {"a", "b"}
    assert mutation_test.changed_catalog_layers("base", {"README.md"}) == set()
    (tmp_path / "a.py").write_text("MUTATIONS = make_cases()", encoding="utf-8")
    assert mutation_test.changed_catalog_layers("base", names) is None
    del previous["a.py"]
    assert mutation_test.changed_catalog_layers("base", names) is None


def test_parallel_groups_separates_slow_browser_work(monkeypatch):
    """実測の長いブラウザー・単体試験を先に配置し、未知の試験にも正の重みを付ける。"""
    from collections import Counter

    browser = "tests/e2e/browser/"
    long_tests = {
        "long-restoration": browser
        + "test_product_registration_cancel.py::test_product_registration_cancel_restores_inventory",
        "long-catalog": browser + "test_portal.py::test_catalog_interest_screen",
    }
    tests = {f"future-{i}": browser + "test_future.py::test_case" for i in range(8)} | long_tests
    cases = tuple(
        mutation_test.Mutation(layer, layer, "view.py", "True", "False", test)
        for layer, test in tests.items()
    )
    monkeypatch.setattr(mutation_test, "MUTATIONS", cases)
    groups = mutation_test.parallel_groups(set(tests))
    assert len(groups) == 8
    assert Counter(part for group in groups for part in group) == Counter(tests.keys())
    assert all([layer] in groups for layer in long_tests), "[mutation-measured-work-balance]"

    ordinary = mutation_test.Mutation("future", "単体例", "logic.py", "True", "False", "test_unit.py")
    expensive = mutation_test.Mutation(
        "operation-crud", "操作契約", "logic.py", "True", "False", "test_unit.py"
    )
    unknown_browser = cases[0]
    assert 0 < mutation_test.estimated_work_seconds([ordinary])
    assert mutation_test.estimated_work_seconds([expensive]) > mutation_test.estimated_work_seconds(
        [ordinary]
    ), "[mutation-measured-unit-cost] 実測の長い層が通常の単体試験と同じ見積もりになっています"
    assert mutation_test.estimated_work_seconds([ordinary]) < mutation_test.estimated_work_seconds(
        [unknown_browser]
    )
