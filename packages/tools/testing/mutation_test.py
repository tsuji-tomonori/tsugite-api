"""代表的な回帰を注入し、ローカルの単体テストが検出するか確かめる。"""

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import tomllib
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from xml.etree import ElementTree

if TYPE_CHECKING or __package__:
    from .issue_feedback import failure_observation
    from .mutations import CATALOGS, MUTATIONS
    from .mutations import Mutation as Mutation
else:
    from issue_feedback import failure_observation
    from mutations import CATALOGS, MUTATIONS
    from mutations import Mutation as Mutation

ROOT = Path(__file__).resolve().parents[3]
CATALOG_PATHS = {Path(c.__file__).relative_to(ROOT).as_posix() for c in CATALOGS if c.__file__}


def copy_sources(workspace):
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).split(b"\0")
    for name in filter(None, paths):
        path = Path(os.fsdecode(name))
        target = workspace / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, target)


def run_test(workspace, target):
    report = workspace / "mutation-test.xml"
    report.unlink(missing_ok=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    if target.startswith("tests/e2e/browser/"):
        # pytestのpythonpathはポータルの子プロセスには継承されない。
        # 元のチェックアウトやeditable installではなく、変異を入れた一時コピーを使う。
        with (workspace / "pyproject.toml").open("rb") as manifest:
            sources = tomllib.load(manifest)["tool"]["pytest"]["ini_options"]["pythonpath"]
        env["PYTHONPATH"] = os.pathsep.join(str(workspace / path) for path in sources)
        subprocess.run(
            [sys.executable, "packages/tools/packaging/build_frontend.py"],
            cwd=workspace,
            env=env,
            check=True,
        )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", f"--junitxml={report}", target],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    cases = list(ElementTree.parse(report).iter("testcase")) if report.exists() else []
    return result, cases


def detected(
    returncode: int,
    cases: list[ElementTree.Element],
    target: str = "",
    observation: str | None = None,
) -> bool:
    if returncode != 1 or any(
        c.find("error") is not None or c.find("skipped") is not None for c in cases
    ):
        return False
    failures = [case for case in cases if case.find("failure") is not None]
    if observation is None:
        return bool(failures)
    if len(cases) != 1 or len(failures) != 1:
        return False
    nodes = failures[0].findall("properties/property[@name='nodeid']")
    return (
        len(nodes) == 1
        and nodes[0].get("value") == target
        and failure_observation(failures[0]) == observation
    )


def catalog_snapshot(source: str) -> tuple[str, dict[str, set[str]]]:
    """実行器の構文と、層ごとの静的な変異定義を分ける。"""
    tree = ast.parse(source)
    layers: dict[str, set[str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or ast.unparse(node.targets[0]) != "MUTATIONS":
            continue
        if not isinstance(node.value, ast.Tuple):
            break
        for entry in node.value.elts:
            if (
                not isinstance(entry, ast.Call)
                or ast.unparse(entry.func) != "Mutation"
                or entry.keywords
            ):
                raise ValueError("静的な変異定義ではありません")
            values = [ast.literal_eval(arg) for arg in entry.args]
            if len(values) not in (6, 7) or not all(isinstance(value, str) for value in values):
                raise ValueError("変異定義の引数が不正です")
            layers.setdefault(values[0], set()).add(ast.dump(entry))
        node.value.elts.clear()
        return ast.dump(tree), layers
    raise ValueError("変異定義がありません")


def catalog_changes(previous: str, current: str) -> set[str] | None:
    """実行器が同じなら、追加・削除・更新された定義が属する層を返す。"""
    try:
        old_runner, old = catalog_snapshot(previous)
        new_runner, new = catalog_snapshot(current)
    except (SyntaxError, ValueError) as error:
        print(f"変異定義を比較できないため全層を検証します: {error}", file=sys.stderr)
        return None
    if old_runner != new_runner:
        return None
    return {layer for layer in new if old.get(layer) != new[layer]}


def changed_catalog_layers(base: str, paths: set[str]) -> set[str] | None:
    """変更された定義ファイルから、再検証する層を合算する。"""
    layers: set[str] = set()
    for path in sorted(paths & CATALOG_PATHS):
        old = subprocess.run(["git", "show", f"{base}:{path}"], capture_output=True)
        if old.returncode:
            return None
        delta = catalog_changes(old.stdout.decode(), (ROOT / path).read_text(encoding="utf-8"))
        if delta is None:
            return None
        layers.update(delta)
    return layers


def changed_layers(paths: set[str], catalog: set[str] | None = None) -> set[str]:
    """変更した配布単位・開発ツールの分野に登録した変異を選ぶ。"""

    def area(path: str) -> tuple[str, ...]:
        parts = Path(path).parts
        if parts[:2] == ("packages", "tools") or parts[:1] == ("tests",):
            return parts[:3]
        return parts[:2] if parts[:1] == ("packages",) else parts

    shared = {
        "packages/tools/testing/mutation_test.py",
        "packages/tools/testing/mutations/__init__.py",
        "packages/tools/testing/mutations/_case.py",
        ".github/workflows/mutation.yml",
        "Taskfile.yml",
        "pyproject.toml",
        "uv.lock",
        ".python-version",
        "conftest.py",
    }
    if paths & shared or (paths & CATALOG_PATHS and catalog is None):
        return {entry.layer for entry in MUTATIONS}
    changed = {area(path) for path in paths - CATALOG_PATHS}
    return (catalog or set()) | {
        entry.layer
        for entry in MUTATIONS
        if area(entry.source) in changed or entry.test.partition("::")[0] in paths
    }


def browser_case(mutation: Mutation) -> bool:
    """実ブラウザーの準備が必要なケースを見分ける。"""
    return mutation.test.startswith("tests/e2e/browser/")


def work_cases(work: str) -> list[Mutation]:
    """論理層の名前、または名前と分割番号から検証するケースを決める。"""
    layer, sep, shard = work.partition("~")
    cases = [case for case in MUTATIONS if case.layer == layer]
    if not cases:
        raise ValueError(f"変異の層がありません: {layer}")
    if not sep:
        return cases
    index, number = (int(value) for value in shard.split("~"))
    if not 1 <= index <= number <= len(cases):
        raise ValueError(f"変異の分割番号が不正です: {work}")
    first, last = (len(cases) * offset // number for offset in (index - 1, index))
    return cases[first:last]


# Verify 51250943217 の同じテストを使う変異2件ずつの実測。
# 分割番号ではなくテストIDで補正し、カタログ内の並びが変わっても追従する。
SLOW_BROWSER_SECONDS = {
    "tests/e2e/browser/test_portal.py::test_catalog_interest_screen": 84,
    "tests/e2e/browser/test_product_registration_cancel.py::test_product_registration_cancel_restores_inventory": 145,
}
# Verify 52245723359・52257651121 で、6件以上の非ブラウザー層のうち両回とも
# 見積もりを20秒以上超えた層。2回の平均から起動分を除き、1件あたりの秒数を丸めた。
SLOW_UNIT_SECONDS = {
    "backend": 10,
    "cedar": 14,
    "generated-docs": 16,
    "infra": 15,
    "operation-crud": 13,
    "racing-operations": 14,
    "read-sets": 15,
    "refinement": 16,
}


def estimated_work_seconds(cases: list[Mutation]) -> int:
    """既存枠への配置だけに用いる作業時間の概算を返す。"""
    # Verify 51250943217 の通常試験、ブラウザー試験、手動導線の実測から丸めた重み。
    # 未計測の試験にも種別に応じた正値を付け、作業ごとに起動の余裕も見込む。
    return 7 + sum(
        SLOW_BROWSER_SECONDS.get(case.test, 50 if case.layer == "manual-e2e" else 41)
        if browser_case(case)
        else SLOW_UNIT_SECONDS.get(case.layer, 7)
        for case in cases
    )


def parallel_groups(layers: set[str]) -> list[list[str]]:
    """1組に集中するブラウザー検査を分け、既存の上限8組の中で所要時間をならす。"""
    if not layers:
        return []

    def weight(cases: list[Mutation]) -> int:
        # PR #400 の実測ではブラウザー1件が約34秒、後続の小層は1件あたり概ね10秒台。
        # 合否ではなく組み分けだけに使う概算。実行するケース数を変えない。
        return sum(3 if browser_case(case) else 1 for case in cases)

    cases_by_layer = {layer: work_cases(layer) for layer in sorted(layers)}
    slots = min(8, sum(map(len, cases_by_layer.values())))
    target = ceil(sum(map(weight, cases_by_layer.values())) / slots)
    work = {}
    for layer, cases in cases_by_layer.items():
        load = weight(cases)
        count = min(len(cases), ceil(load / target)) if any(map(browser_case, cases)) else 1
        if layer == "manual-e2e":
            # 3区分では一部だけで約33分かかり、同じ組の後続検証が40分以内に終わらなかった。
            count = min(len(cases), max(count, 5))
        if count == 1:
            work[layer] = estimated_work_seconds(cases)
        else:
            for index in range(1, count + 1):
                part = f"{layer}~{index}~{count}"
                work[part] = estimated_work_seconds(work_cases(part))
    groups: list[list[str]] = [[] for _ in range(slots)]
    for part in sorted(work, key=lambda name: (-work[name], name)):
        group = min(groups, key=lambda names: sum(work[name] for name in names))
        group.append(part)
    return [group for group in groups if group]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--layer", choices=sorted({entry.layer for entry in MUTATIONS}), action="append")
    mode.add_argument("--work", metavar="LAYER[~PART~COUNT]", help="CIが割り当てた層または分割を検証")
    mode.add_argument("--list-layers", metavar="BASE")
    args = parser.parse_args()
    if args.list_layers is not None:
        layers = {entry.layer for entry in MUTATIONS}
        if args.list_layers:
            base = subprocess.check_output(
                ["git", "merge-base", args.list_layers, "HEAD"], text=True
            ).strip()
            files = subprocess.check_output(
                ["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD"]
            )
            changed = {os.fsdecode(path) for path in files.split(b"\0") if path}
            layers = changed_layers(changed, changed_catalog_layers(base, changed))
        groups = [
            {
                "layers": group,
                "browser": any(browser_case(c) for part in group for c in work_cases(part)),
            }
            for group in parallel_groups(layers)
        ]
        print("groups=" + json.dumps(groups))
        return 0
    if args.work is not None:
        try:
            selected = work_cases(args.work)
        except ValueError as error:
            parser.error(str(error))
    else:
        selected = [entry for entry in MUTATIONS if not args.layer or entry.layer in args.layer]
    failed = []
    with TemporaryDirectory(prefix="tsugite-mutation-") as directory:
        workspace = Path(directory)
        copy_sources(workspace)
        for mutation in selected:
            baseline, cases = run_test(workspace, mutation.test)
            if (
                baseline.returncode
                or not cases
                or any(case.find("skipped") is not None for case in cases)
            ):
                print(baseline.stdout + baseline.stderr, file=sys.stderr)
                failed.append(f"{mutation.name}（基準テストが成功しなかった）")
                continue
            path = workspace / mutation.source
            source = path.read_text(encoding="utf-8")
            if source.count(mutation.before) != 1:
                failed.append(f"{mutation.name}（変更対象を特定できなかった）")
                continue
            path.write_text(source.replace(mutation.before, mutation.after, 1), encoding="utf-8")
            try:
                result, cases = run_test(workspace, mutation.test)
            finally:
                path.write_text(source, encoding="utf-8")
            if mutation.observation:
                actual = [
                    (case.find("properties/property[@name='nodeid']"), failure_observation(case))
                    for case in cases
                    if case.find("failure") is not None
                ]
                print(f"{mutation.name} 期待: {mutation.test} [{mutation.observation}]")
                for node, point in actual:
                    print(
                        f"実測: {node.get('value') if node is not None else 'nodeid欠落'} [{point or '理由欠落'}]"
                    )
            else:
                print(f"{mutation.name} 観測点未照合: {mutation.test}")
            if detected(result.returncode, cases, mutation.test, mutation.observation):
                print(f"検出: {mutation.layer} / {mutation.name}", flush=True)
            else:
                print(result.stdout + result.stderr, file=sys.stderr)
                failed.append(f"{mutation.name}（対象テストの失敗で検出できなかった）")
    print(f"{len(selected) - len(failed)}/{len(selected)} 件の変更を検出")
    for failure in failed:
        print(failure, file=sys.stderr)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
