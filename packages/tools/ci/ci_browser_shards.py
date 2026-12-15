"""ブラウザーE2Eをファイル単位で分割し、同じ先端の全計測と証跡を合算する。"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import pytest
from coverage import CoverageData

from packages.tools.ci.browser_timings import DEFAULT_CASE_MS, FILE_TIMINGS
from packages.tools.ci.ci_coverage_parts import ARTIFACTS, part_name, run_parts

BROWSER = "tests/e2e/browser"
PART = Path("coverage-parts") / part_name(BROWSER)
JUNIT = Path(PART.stem + ".xml")
MANIFEST = Path("browser-shard.json")


def partitions(nodes: list[str], count: int) -> list[list[str]]:
    groups: dict[str, list[str]] = {}
    for node in sorted(nodes):
        groups.setdefault(node.split("::", 1)[0], []).append(node)
    weights = {}
    for path, group in groups.items():
        size, elapsed = FILE_TIMINGS.get(path.removeprefix(BROWSER + "/"), (0, 0))
        weights[path] = elapsed if size == len(group) else DEFAULT_CASE_MS * len(group)

    shards: list[list[str]] = [[] for _ in range(count)]
    totals = [0] * count
    for path in sorted(groups, key=lambda name: (-weights[name], name)):
        index = min(range(count), key=lambda i: (totals[i], len(shards[i]), i))
        shards[index].extend(groups[path])
        totals[index] += weights[path]
    return [sorted(shard) for shard in shards]


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    count = int(os.environ["TSUGITE_BROWSER_SHARDS"])
    index = int(os.environ["TSUGITE_BROWSER_SHARD"])
    nodes = sorted(item.nodeid for item in items)
    selected = partitions(nodes, count)[index]
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS / MANIFEST).write_text(
        json.dumps(
            {
                "commit": os.environ["TSUGITE_BROWSER_COMMIT"],
                "index": index,
                "count": count,
                "nodes": nodes,
                "selected": selected,
            }
        )
        + "\n"
    )
    chosen = set(selected)
    removed = [item for item in items if item.nodeid not in chosen]
    items[:] = [item for item in items if item.nodeid in chosen]
    config.hook.pytest_deselected(items=removed)


def run_shard(index, count, commit):
    os.environ.update(
        TSUGITE_BROWSER_SHARD=str(index),
        TSUGITE_BROWSER_SHARDS=str(count),
        TSUGITE_BROWSER_COMMIT=commit,
    )
    run_parts([BROWSER], pytest_args=["-p", "packages.tools.ci.ci_browser_shards"])


def collect_nodes(count: int, commit: str) -> list[str]:
    manifest = ARTIFACTS / MANIFEST
    manifest.unlink(missing_ok=True)
    env = {
        **os.environ,
        "TSUGITE_BROWSER_SHARD": "0",
        "TSUGITE_BROWSER_SHARDS": str(count),
        "TSUGITE_BROWSER_COMMIT": commit,
    }
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            BROWSER,
            "-p",
            "packages.tools.ci.ci_browser_shards",
        ],
        env=env,
        check=True,
    )
    recorded = json.loads(manifest.read_text())
    manifest.unlink()
    return recorded["nodes"]


def junit_nodes(root: ElementTree.Element) -> Counter[str]:
    return Counter(
        prop.attrib["value"]
        for case in root.iter("testcase")
        if (prop := case.find("properties/property[@name='nodeid']")) is not None
    )


def merge_shards(
    source: Path,
    destination: Path,
    count: int,
    commit: str,
    *,
    expected: list[str] | None = None,
):
    reports = ElementTree.Element("testsuites")
    coverage_path = destination / PART
    coverage_path.parent.mkdir(parents=True, exist_ok=True)
    combined = CoverageData(basename=str(coverage_path))
    combined.erase()
    for index in range(count):
        folder = source / f"verify-browser-{index}"
        manifest = json.loads((folder / MANIFEST).read_text())
        nodes = manifest["nodes"]
        if (
            manifest["commit"] != commit
            or manifest["index"] != index
            or manifest["count"] != count
            or len(nodes) != len(set(nodes))
        ):
            raise ValueError("ブラウザー分割のコミットまたは収集結果が不正です")
        if expected is None:
            expected = nodes
        selected = partitions(nodes, count)[index]
        if nodes != expected or manifest["selected"] != selected or not selected:
            raise ValueError("ブラウザー分割の収集対象が一致しません")
        report = ElementTree.parse(folder / JUNIT)
        if junit_nodes(report.getroot()) != Counter(selected):
            raise ValueError("ブラウザー分割のJUnitに欠落または重複があります")
        if len(list(report.iter("testcase"))) != len(selected):
            raise ValueError("ブラウザー分割のJUnitに未識別の結果があります")
        if any(tag.tag in {"skipped", "failure", "error"} for tag in report.iter()):
            raise ValueError("ブラウザー分割のJUnitに未成功の結果があります")
        reports.extend(report.iter("testsuite"))
        part = folder / PART
        if not part.is_file() or not part.stat().st_size:
            raise ValueError("ブラウザー分割のカバレッジがありません")
        measured = CoverageData(basename=str(part))
        measured.read()
        if not measured.has_arcs():
            raise ValueError("ブラウザー分割の分岐が計測されていません")
        combined.update(measured)
        for file in sorted(folder.rglob("*")):
            relative = file.relative_to(folder)
            if not file.is_file() or relative in {MANIFEST, JUNIT, PART, PART.with_suffix(".json")}:
                continue
            target = destination / relative
            if relative in {JUNIT.with_suffix(".md"), JUNIT.with_suffix(".html")}:
                target = target.with_stem(f"{target.stem}-{index}")
            if target.exists() and target.read_bytes() != file.read_bytes():
                raise ValueError(f"ブラウザー分割の成果物が衝突しました: {relative}")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
    combined.write()
    executed = sorted(
        Path(name).as_posix() for name in combined.measured_files() if combined.lines(name)
    )
    coverage_path.with_suffix(".json").write_text(json.dumps(executed) + "\n")
    ElementTree.ElementTree(reports).write(destination / JUNIT, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, required=True)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--index", type=int)
    operation.add_argument("--merge", type=Path)
    parser.add_argument("--verify-collection", action="store_true")
    args = parser.parse_args()
    if args.count < 1 or (args.index is not None and not 0 <= args.index < args.count):
        parser.error("分割番号が不正です")
    if args.verify_collection and args.merge is None:
        parser.error("独立収集の照合は合算時のみ指定できます")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if args.verify_collection:
        expected_folders = {f"verify-browser-{index}" for index in range(args.count)}
        if {path.name for path in args.merge.iterdir()} != expected_folders:
            raise ValueError("ブラウザー分割の成果物が予定された組と一致しません")
        expected = collect_nodes(args.count, commit)
        merge_shards(args.merge, ARTIFACTS, args.count, commit, expected=expected)
    elif args.merge is not None:
        merge_shards(args.merge, ARTIFACTS, args.count, commit)
    else:
        run_shard(args.index, args.count, commit)


if __name__ == "__main__":
    main()
