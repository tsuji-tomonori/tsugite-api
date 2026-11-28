"""各物理テーブルの形式仕様と、変更提案で必須の検証経路を照合する。"""

from pathlib import Path

import yaml
from tsugite_db.design_names import design_tables

from ..core.project import ROOT


def test_each_physical_table_has_one_model():
    """業務テーブルと移行版管理テーブルに同名のQuint仕様が一つずつある。"""
    expected = {table.name for table, _ in design_tables()}
    specs = (ROOT / "tests/formal/tables").glob("*.qnt")
    assert {path.stem for path in specs} == expected


def test_table_verification_blocks_merge():
    """全表のモデル検査、移行の往復とCRUD観測の失敗が変更提案の合否に伝わる。"""
    jobs = yaml.load(
        (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )["jobs"]
    job = jobs["table-contracts"]
    assert "if" not in job and "continue-on-error" not in job
    commands = [step["run"] for step in job["steps"] if "run" in step and "if" not in step]
    for required in (
        "tests.formal.tables.changes",
        "bash tests/formal/tables/check.sh",
        "test_table_migrations.py",
        "tests.support.table_crud",
    ):
        assert any(required in command for command in commands), required
    runner = Path(ROOT, "tests/formal/tables/check.sh").read_text(encoding="utf-8")
    assert "tests/formal/tables/*.qnt" in runner and "--backend=tlc --invariant=safe" in runner
    uploads = [
        s["with"] for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")
    ]
    assert any("artifacts/formal/tables/*.log" in u["path"] for u in uploads)
    assert "table-contracts" in jobs["test"]["needs"]
    assert any(
        step.get("env", {}).get("TABLE_RESULT") == "${{ needs.table-contracts.result }}"
        and 'test "$TABLE_RESULT" = success' in step.get("run", "")
        for step in jobs["test"]["steps"]
    )
