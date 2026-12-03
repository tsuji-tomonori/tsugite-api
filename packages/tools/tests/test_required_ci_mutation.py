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


def test_parallel_groups_cover_each_selected_layer_once():
    """少数の層は個別に、全層は最大8組で、重複や漏れなく同じ順序で並列実行する。"""
    layers = {entry.layer for entry in mutation_test.MUTATIONS}
    assert mutation_test.parallel_groups(set()) == []
    assert {tuple(group) for group in mutation_test.parallel_groups({"infra", "frontend"})} == {
        ("infra",),
        ("frontend",),
    }
    groups = mutation_test.parallel_groups(layers)
    assert len(groups) == 8
    assert sorted(layer for group in groups for layer in group) == sorted(layers)
    assert groups == mutation_test.parallel_groups(set(reversed(sorted(layers))))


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
