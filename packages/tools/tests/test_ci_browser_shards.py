"""ブラウザー分割の完全性とJUnit・分岐カバレッジの合算を検証する。"""

import json
from types import SimpleNamespace
from unittest.mock import Mock
from xml.etree import ElementTree

import pytest
from coverage import CoverageData

from packages.tools.ci import ci_browser_shards as shards

NODES = ["test_a.py::test_one[1]", "test_a.py::test_one[2]", "test_b.py::test_two"]
COMMIT = "abc"


def sample_shards(source):
    for index, selected in enumerate(shards.partitions(NODES, 2)):
        folder = source / f"verify-browser-{index}"
        (folder / shards.PART).parent.mkdir(parents=True)
        (folder / shards.MANIFEST).write_text(
            json.dumps(
                {"commit": COMMIT, "index": index, "count": 2, "nodes": NODES, "selected": selected}
            )
        )
        root = ElementTree.Element("testsuite")
        for node in selected:
            case = ElementTree.SubElement(root, "testcase", name=node)
            props = ElementTree.SubElement(case, "properties")
            ElementTree.SubElement(props, "property", name="nodeid", value=node)
        ElementTree.ElementTree(root).write(folder / shards.JUNIT)
        data = CoverageData(basename=str(folder / shards.PART))
        data.add_arcs({"app.py": [(index + 1, index + 2)]})
        data.write()
        (folder / shards.PART.with_suffix(".json")).write_text('["app.py"]')
        (folder / shards.JUNIT.with_suffix(".md")).write_text(str(index))
        (folder / f"shot-{index}.png").write_bytes(b"image")


def test_partition_is_complete_stable_and_keeps_variants():
    """収集順が変わっても重複や漏れなく分割し、同じファイルの条件を同じ組に置く。"""
    groups = shards.partitions(NODES, 2)
    assert groups == shards.partitions(list(reversed(NODES)), 2)
    assert groups == [NODES[:2], NODES[2:]]
    assert sorted(node for group in groups for node in group) == NODES


def test_collection_records_all_nodes_and_runs_only_its_shard(tmp_path, monkeypatch):
    """各組が全収集結果と選択結果を保存し、担当外のテストを実行しない。"""
    monkeypatch.setattr(shards, "ARTIFACTS", tmp_path)
    monkeypatch.setenv("TSUGITE_BROWSER_SHARDS", "2")
    monkeypatch.setenv("TSUGITE_BROWSER_SHARD", "1")
    monkeypatch.setenv("TSUGITE_BROWSER_COMMIT", COMMIT)
    config = SimpleNamespace(hook=Mock())
    items = [SimpleNamespace(nodeid=node) for node in NODES]
    shards.pytest_collection_modifyitems(config, items)
    assert [item.nodeid for item in items] == NODES[2:]
    assert json.loads((tmp_path / shards.MANIFEST).read_text())["nodes"] == NODES
    assert len(config.hook.pytest_deselected.call_args.kwargs["items"]) == 2


def test_merge_preserves_all_nodes_arcs_and_evidence(tmp_path):
    """両組のJUnit・実行分岐・画面証跡を再実行せずに既存形式へ合算する。"""
    source, output = tmp_path / "source", tmp_path / "out"
    sample_shards(source)
    shards.merge_shards(source, output, 2, COMMIT)
    assert set(shards.junit_nodes(ElementTree.parse(output / shards.JUNIT).getroot())) == set(NODES)
    data = CoverageData(basename=str(output / shards.PART))
    data.read()
    assert set(data.arcs("app.py") or []) == {(1, 2), (2, 3)}
    assert json.loads((output / shards.PART.with_suffix(".json")).read_text()) == ["app.py"]
    assert (output / "tests-e2e-browser-0.md").read_text() == "0"
    assert (output / "tests-e2e-browser-1.md").read_text() == "1"
    assert (output / "shot-0.png").is_file() and (output / "shot-1.png").is_file()


def test_missing_or_duplicate_junit_is_rejected(tmp_path):
    """収集済みの条件が欠落・重複しているJUnitを合格として集約しない。"""
    source = tmp_path / "source"
    sample_shards(source)
    path = source / "verify-browser-0" / shards.JUNIT
    tree = ElementTree.parse(path)
    tree.getroot().remove(tree.getroot()[0])
    tree.getroot().append(tree.getroot()[0])
    tree.write(path)
    with pytest.raises(ValueError, match="JUnitに欠落"):
        shards.merge_shards(source, tmp_path / "duplicate", 2, COMMIT)
    tree.getroot().remove(tree.getroot()[0])
    tree.write(path)
    with pytest.raises(ValueError, match="JUnitに欠落"):
        shards.merge_shards(source, tmp_path / "missing", 2, COMMIT)


def test_missing_or_foreign_shard_is_rejected(tmp_path):
    """組の欠落・異なる先端コミット・未収集の条件を拒否する。"""
    source = tmp_path / "source"
    sample_shards(source)
    with pytest.raises(ValueError, match="コミット"):
        shards.merge_shards(source, tmp_path / "foreign", 2, "different")
    path = source / "verify-browser-1" / shards.MANIFEST
    original = path.read_text()
    path.unlink()
    with pytest.raises(FileNotFoundError):
        shards.merge_shards(source, tmp_path / "missing", 2, COMMIT)
    value = json.loads(original)
    value["nodes"] = value["nodes"][1:]
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="収集対象"):
        shards.merge_shards(source, tmp_path / "different", 2, COMMIT)


def test_coverage_and_artifact_collision_are_rejected(tmp_path):
    """分岐のない計測・欠けた計測・異なる内容の同名画面証跡を拒否する。"""
    source = tmp_path / "source"
    sample_shards(source)
    first = source / "verify-browser-0"
    second = source / "verify-browser-1"
    (second / "shot-0.png").write_bytes(b"different")
    with pytest.raises(ValueError, match="衝突"):
        shards.merge_shards(source, tmp_path / "collision", 2, COMMIT)
    (second / "shot-0.png").write_bytes(b"image")
    part = first / shards.PART
    part.unlink()
    with pytest.raises(ValueError, match="カバレッジがありません"):
        shards.merge_shards(source, tmp_path / "missing", 2, COMMIT)
    data = CoverageData(basename=str(part))
    data.add_lines({"app.py": {1}})
    data.write()
    with pytest.raises(ValueError, match="分岐"):
        shards.merge_shards(source, tmp_path / "lines", 2, COMMIT)


def test_run_shard_uses_same_coverage_runner(monkeypatch):
    """分割実行でも既存のカバレッジ計測器とJUnit出力規約を使用する。"""
    run = Mock()
    monkeypatch.setattr(shards, "run_parts", run)
    for key in ("TSUGITE_BROWSER_SHARD", "TSUGITE_BROWSER_SHARDS", "TSUGITE_BROWSER_COMMIT"):
        monkeypatch.setenv(key, "")
    shards.run_shard(0, 2, COMMIT)
    run.assert_called_once_with(
        [shards.BROWSER], pytest_args=["-p", "packages.tools.ci.ci_browser_shards"]
    )


def test_cli_rejects_invalid_shards_and_dispatches(tmp_path, monkeypatch):
    """不正な分割数や番号を拒否し、正しい場合だけ同じ先端で実行または合算する。"""
    import sys

    commit = Mock(return_value=COMMIT + "\n")
    run = Mock()
    merge = Mock()
    monkeypatch.setattr(shards.subprocess, "check_output", commit)
    monkeypatch.setattr(shards, "run_shard", run)
    monkeypatch.setattr(shards, "merge_shards", merge)
    for args in (["--count", "0", "--index", "0"], ["--count", "2", "--index", "2"]):
        monkeypatch.setattr(sys, "argv", ["shards", *args])
        with pytest.raises(SystemExit) as result:
            shards.main()
        assert result.value.code == 2
    commit.assert_not_called()
    monkeypatch.setattr(sys, "argv", ["shards", "--count", "2", "--index", "1"])
    shards.main()
    run.assert_called_once_with(1, 2, COMMIT)
    monkeypatch.setattr(sys, "argv", ["shards", "--count", "2", "--merge", str(tmp_path)])
    shards.main()
    merge.assert_called_once_with(tmp_path, shards.ARTIFACTS, 2, COMMIT)


def test_manifest_metadata_and_unidentified_junit_are_rejected(tmp_path):
    """誤った分割番号・分割数・重複収集・未識別JUnitを拒否する。"""
    source = tmp_path / "source"
    sample_shards(source)
    folder = source / "verify-browser-0"
    path = folder / shards.MANIFEST
    original = json.loads(path.read_text())
    for key, invalid in (("index", 1), ("count", 3), ("nodes", NODES + NODES)):
        path.write_text(json.dumps({**original, key: invalid}))
        with pytest.raises(ValueError, match="コミットまたは収集結果"):
            shards.merge_shards(source, tmp_path / key, 2, COMMIT)
    path.write_text(json.dumps(original))
    report = folder / shards.JUNIT
    tree = ElementTree.parse(report)
    ElementTree.SubElement(tree.getroot(), "testcase", name="unidentified")
    tree.write(report)
    with pytest.raises(ValueError, match="未識別"):
        shards.merge_shards(source, tmp_path / "unidentified", 2, COMMIT)


def test_slowest_files_are_separated_without_losing_variants(monkeypatch):
    """件数順では同じ組になる長い二つのファイルを分け、全条件を一度ずつ割り当てる。"""
    files = {"a.py": (1, 90), "b.py": (1, 10), "c.py": (1, 80), "d.py": (1, 20)}
    monkeypatch.setattr(shards, "FILE_TIMINGS", files)
    nodes = [f"{shards.BROWSER}/{file}::test" for file in files]
    a, b, c, d = nodes
    groups = shards.partitions(nodes, 2)
    assert groups == [[a, b], [c, d]], "[browser-duration-order]"
    assert groups == shards.partitions(nodes[::-1], 2)
    assert sorted(node for group in groups for node in group) == nodes


def test_unmeasured_files_use_the_current_condition_count(monkeypatch):
    """新規ファイルと測定後に条件数が変わったファイルには現在の件数を使う。"""
    monkeypatch.setattr(shards, "DEFAULT_CASE_MS", 10)
    monkeypatch.setattr(shards, "FILE_TIMINGS", {"a.py": (1, 999), "b.py": (1, 25)})
    a, b, c = [f"{shards.BROWSER}/{file}.py::test" for file in "abc"]
    nodes = [a + "[1]", a + "[2]", b, c]
    assert shards.partitions(nodes, 2) == [[b], [nodes[0], nodes[1], c]], "[browser-duration-count]"
    assert shards.partitions(nodes, 3) == [[b], nodes[:2], [c]]


def test_merge_rejects_failed_or_skipped_results(tmp_path):
    """識別子と件数が正しくてもスキップ・失敗・エラーは合算しない。"""
    source = tmp_path / "source"
    sample_shards(source)
    path = source / "verify-browser-1" / shards.JUNIT
    original = path.read_bytes()
    for status in ("skipped", "failure", "error"):
        root = ElementTree.fromstring(original)
        ElementTree.SubElement(root[0], status)
        ElementTree.ElementTree(root).write(path)
        with pytest.raises(ValueError, match="未成功"):
            shards.merge_shards(source, tmp_path / status, 2, COMMIT)


def test_timing_snapshot_cannot_exclude_files_or_change_the_merge_plan(tmp_path, monkeypatch):
    """参考値はすべて正とし、実行と合算の割当が異なるときは結果を拒否する。"""
    assert shards.FILE_TIMINGS and shards.DEFAULT_CASE_MS > 0
    assert all(count > 0 and ms > 0 for count, ms in shards.FILE_TIMINGS.values())
    source = tmp_path / "source"
    sample_shards(source)
    monkeypatch.setattr(shards, "FILE_TIMINGS", {"test_a.py": (2, 10), "test_b.py": (1, 20)})
    with pytest.raises(ValueError, match="収集対象"):
        shards.merge_shards(source, tmp_path / "mismatch", 2, COMMIT)
