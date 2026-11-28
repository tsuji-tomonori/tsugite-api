"""テーブル定義・移行処理・形式仕様の分岐点からの対応付けを検証する。"""

import pytest

from tests.formal.tables.changes import MODELS, REVISIONS, SPECS, SRC, changed_tables, check_tables

ASSETS = MODELS + "assets.py"
ROUTES = MODELS + "asset_routes.py"
MIGRATION = REVISIONS + "v001.py"
HELPER = SRC + "tsugite_db/migration_columns.py"
BEFORE = {
    ASSETS: 'class Asset(Base):\n    __tablename__ = "assets"\n    owner = Column(String(64))',
    ROUTES: 'class Route(Base):\n    __tablename__ = "asset_routes"',
    MIGRATION: (
        "from tsugite_db.migration_columns import add\n"
        "def upgrade():\n"
        '    add("assets", "owner")\n'
        '    add("asset_routes", "slug")\n'
    ),
    HELPER: "def add(table, column):\n    op.add_column(table, column)",
}


def test_scopes_migrations_helpers_and_table_removal():
    """片方の表だけの変更・共用関数の変更・改名と削除でそれぞれ対象表を特定する。"""
    assert changed_tables(BEFORE, {**BEFORE, MIGRATION: BEFORE[MIGRATION].replace("slug", "route")}) == {
        "asset_routes"
    }
    assert changed_tables(
        BEFORE, {**BEFORE, HELPER: BEFORE[HELPER].replace("add_column", "drop_column")}
    ) == {"assets", "asset_routes"}
    assert changed_tables(BEFORE, {**BEFORE, ASSETS: BEFORE[ASSETS].replace('"assets"', '"items"')}) == {
        "assets",
        "items",
    }
    assert changed_tables(BEFORE, {k: v for k, v in BEFORE.items() if k != ASSETS}) == {"assets"}
    assert (
        changed_tables(
            BEFORE, {**BEFORE, ASSETS: '"""日本語の業務名。"""\n' + BEFORE[ASSETS] + "\n# 注釈"}
        )
        == set()
    )


def test_table_changes_require_matching_spec():
    """対応する列・不変条件・参照先の変更を認め、別表・注釈・未使用の宣言だけの変更を拒否する。"""
    asset = SPECS + "assets.qnt"
    route = SPECS + "asset_routes.qnt"
    shared = SPECS + "lib/lifecycle.qnt"
    files = {
        asset: (
            'module assets {\n  import lifecycle(limit = 2) as rule from "./lib/lifecycle"\n'
            '  pure val columns = ["owner"]\n  val safe = rule::valid\n}'
        ),
        route: 'module asset_routes { pure val columns = ["slug"] }',
        shared: "module lifecycle { const limit: int\n val valid = limit > 0 }",
    }
    required = changed_tables(BEFORE, {**BEFORE, ASSETS: BEFORE[ASSETS].replace("64", "80")})
    assert required == {"assets"}
    with pytest.raises(ValueError, match="assets"):
        check_tables(
            required,
            files,
            {
                **files,
                asset: files[asset].replace("val safe", "/* 判定 */ val unused = 0\n val safe"),
                route: files[route].replace("slug", "name"),
            },
        )
    check_tables(required, files, {**files, asset: files[asset].replace("owner", "project")})
    check_tables(required, files, {**files, shared: files[shared].replace("> 0", "> 1")})
