"""DB・移行・APIの詳細化証明を全対象の実登録と照合する。"""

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


def test_all_tables_writes_and_routes_have_refinement_obligations():
    """全物理表・SQL更新経路・非OpenAPIを含む実登録操作を漏れなく分類して証跡を作る。"""
    tables = {table.name for table, _ in design_tables()}
    assert {path.stem for path in (ROOT / "tests/formal/tables").glob("*.qnt")} == tables
    routes = route_obligations()
    assert {entry.operation for entry in routes} == set(snapshot())
    assert len(routes) == len({entry.operation for entry in routes})
    assert all(entry.kind in {"実装適合性", "根拠付き対象外"} for entry in routes)
    assert all(entry.assertion and entry.evidence for entry in routes)
    assert all(
        Path(ROOT, node.partition("::")[0]).is_file() for entry in routes for node in entry.evidence
    )
    linked = requirement_operations()
    assert set(linked) <= {entry.operation for entry in routes}

    writes = write_obligations()
    assert writes and len(writes) == len({entry.operation for entry in writes})
    assert all(set(entry.tables) <= tables and entry.evidence for entry in writes)
    assert all(
        Path(ROOT, node.partition("::")[0]).is_file() for entry in writes for node in entry.evidence
    )
    write_report()


def test_required_refinement_mutations_are_executed_by_the_required_gate():
    """制約・遷移・移行・拒否・部分確定の欠陥を、対象テストを実行する変異として保持する。"""
    by_name = {mutation.name: mutation for mutation in MUTATIONS}
    assert {entry.mutation for entry in MUTATION_OBLIGATIONS} <= set(by_name)
    for entry in MUTATION_OBLIGATIONS:
        mutation = by_name[entry.mutation]
        assert mutation.layer == "refinement", (entry.assertion, mutation.layer)
        test_path = mutation.test.partition("::")[0]
        assert Path(ROOT, test_path).is_file(), (entry.assertion, mutation.test)
