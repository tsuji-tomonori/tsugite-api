"""DB・移行・APIの詳細化証明を全対象の実登録と照合する。"""

import ast
from collections.abc import Iterable
from pathlib import Path

from tsugite_db.design_names import design_tables

from packages.tools.design.operation_requirements import snapshot
from packages.tools.design.refinement_evidence import (
    MUTATION_OBLIGATIONS,
    ROOT,
    requirement_operations,
    route_obligations,
    write_obligations,
    write_report,
)
from packages.tools.testing.mutations import MUTATIONS


def missing_observation_references(root: Path, references: Iterable[str]) -> list[str]:
    """ファイルを実行せず、参照先の関数・メソッドが実際に定義されているか照合する。"""
    parsed: dict[Path, ast.Module] = {}
    missing = []
    for reference in sorted(set(references)):
        filename, _, dotted_name = reference.partition("::")
        path = root / filename
        if not dotted_name or not path.is_file() or path.suffix != ".py":
            missing.append(reference)
            continue
        if path not in parsed:
            parsed[path] = ast.parse(path.read_bytes(), filename=filename)
        nodes = parsed[path].body
        *classes, function = dotted_name.split(".")
        for class_name in classes:
            nodes = next(
                (
                    node.body
                    for node in nodes
                    if isinstance(node, ast.ClassDef) and node.name == class_name
                ),
                [],
            )
        if not any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function
            for node in nodes
        ):
            missing.append(reference)
    return missing


def test_all_tables_writes_and_routes_have_refinement_obligations():
    """全物理表・SQL更新経路・非OpenAPIを含む実登録操作を漏れなく分類して証跡を作る。"""
    tables = {table.name for table, _ in design_tables()}
    assert {path.stem for path in (ROOT / "tests/formal/tables").glob("*.qnt")} == tables
    routes = route_obligations()
    assert {entry.operation for entry in routes} == set(snapshot())
    assert len(routes) == len({entry.operation for entry in routes})
    assert all(entry.kind in {"実装適合性", "根拠付き対象外"} for entry in routes)
    assert all(entry.assertion and entry.evidence for entry in routes)
    linked = requirement_operations()
    assert set(linked) <= {entry.operation for entry in routes}

    writes = write_obligations()
    assert writes and len(writes) == len({entry.operation for entry in writes})
    assert all(set(entry.tables) <= tables and entry.evidence for entry in writes)
    missing = missing_observation_references(
        ROOT, (node for entry in (*routes, *writes) for node in entry.evidence)
    )
    assert not missing, f"[refinement-observation-definition-exists] {missing}"
    write_report()


def test_refinement_evidence_rejects_removed_observations(tmp_path):
    """ファイルが残っていても、削除した関数や別クラスのメソッドを根拠とみなさない。"""
    path = tmp_path / "fixture.py"
    path.write_text(
        '"""def removed():"""\n'
        "async def present(): pass\n"
        "class Observation:\n    def observe(self): pass\n"
        "class Other:\n    def observe_elsewhere(self): pass\n",
        encoding="utf-8",
    )
    valid = ["fixture.py::present", "fixture.py::Observation.observe"]
    broken = ["fixture.py::Observation.observe_elsewhere", "fixture.py::removed"]
    assert not missing_observation_references(tmp_path, valid)
    assert missing_observation_references(tmp_path, valid + broken) == broken


def test_required_refinement_mutations_are_executed_by_the_required_gate():
    """制約・遷移・移行・拒否・部分確定の欠陥を、対象テストを実行する変異として保持する。"""
    by_name = {mutation.name: mutation for mutation in MUTATIONS}
    assert {entry.mutation for entry in MUTATION_OBLIGATIONS} <= set(by_name)
    for entry in MUTATION_OBLIGATIONS:
        mutation = by_name[entry.mutation]
        assert mutation.layer == "refinement", (entry.assertion, mutation.layer)
        test_path = mutation.test.partition("::")[0]
        assert Path(ROOT, test_path).is_file(), (entry.assertion, mutation.test)
