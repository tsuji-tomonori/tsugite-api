"""要件の登録と独立に、各配布単位の収集ケース、実登録、永続化経路と実スキーマを調べる。"""

import ast
import json
import os
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path.cwd()


def collect_suite(directory):
    """同じ名前のモジュールを含むテスト層ごとに、本番CIと同じ方法で収集する。"""
    import pytest

    class Collector:
        def pytest_collection_finish(self, session):
            self.collected = {
                item.nodeid: dict(item.user_properties)["case_description"] for item in session.items
            }
            if len(self.collected) != len(session.items):
                raise ValueError(f"{directory}: テストIDが重複しています")

    collector = Collector()
    code = pytest.main(["--collect-only", "-q", directory], plugins=[collector])
    if code or not collector.collected:
        raise SystemExit(f"{directory}: pytestの収集に失敗しました ({code})")
    print(json.dumps(collector.collected, ensure_ascii=False))


def collect_tests():
    config = tomllib.loads(Path("pyproject.toml").read_text())
    suites = config["tool"]["pytest"]["ini_options"]["testpaths"]
    result = {}
    for suite in [*suites, "tests/e2e/aws", "tests/e2e/deployed", "tests/recovery", "tests/formal"]:
        process = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "collect", suite],
            text=True,
            stdout=subprocess.PIPE,
        )
        if process.returncode:
            raise ValueError(f"{suite}: 収集エラー\n{process.stdout[-3000:]}")
        cases = json.loads(process.stdout.splitlines()[-1])
        if cases.keys() & result.keys():
            raise ValueError(f"{suite}: テスト層の重複")
        result.update(cases)
    return result


def assertion_counts(cases):
    """関数名やパラメーターを残して比較を消す変更を比較元の構文から検出する。"""
    result = {}
    for filename in sorted({node.partition("::")[0] for node in cases}):
        tree = ast.parse(Path(filename).read_bytes())
        for fn in tree.body:
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test_"):
                result[f"{filename}::{fn.name}"] = sum(
                    isinstance(node, ast.Assert)
                    or isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and (node.func.attr.startswith(("assert_", "to_")) or node.func.attr == "raises")
                    for node in ast.walk(fn)
                )
    return result


def persistence():
    """全登録ルートからの到達可能性と、全関数を起点とした更新候補を突き合わせる。"""
    from packages.tools.design.effects import SourceIndex
    from packages.tools.design.generate import catalog, dependencies, symbol
    from packages.tools.design.refinement_evidence import route_obligations

    operations = {
        route.operation: {"scope": route.kind, "reason": route.assertion, "tests": route.evidence}
        for route in route_obligations()
    }
    index = SourceIndex(
        [
            ROOT / "packages" / area
            for area in (
                "backend/src",
                "database/src",
                "logging/src",
                "api-auth/src",
                "tools/operations",
            )
        ]
    )
    reached = set()

    def register(name, roots, path):
        facts = index.trace(roots)
        if facts.unresolved:
            raise ValueError(f"{name}: 対象が未確定の処理 {sorted(facts.unresolved)}")
        reached.update(facts.calls)
        effects = sorted(
            {f"{op} {table} {caller}" for kind, table, op, caller, *_ in facts.effects if kind == "SQL"}
        )
        origin = {fn: str(index.paths[fn].relative_to(ROOT)) for fn in sorted(facts.calls)}
        data = operations[name]
        data["asset_lookup"] = sorted(
            fn
            for fn in facts.calls
            if any(edge[0] == "app.core.catalog.record" for edge in index.inspect(fn).edges)
        )
        for key, value in (("route", path), ("symbols", origin), ("sql", effects)):
            if key in data and data[key] != value:
                raise ValueError(f"{name}: 環境別の静的解析が異なります {key}")
            data[key] = value

    for demo in (True, False):
        for (_, method), (route, operation) in catalog(demo)[1].items():
            path = f"{method} {route.path}"
            name = "portal/" + (operation["operationId"] if route.include_in_schema else path)
            register(name, [symbol(f) for f in dependencies(route.dependant)], path)

    # CloudFormationの初回登録はHTTP要求を通らない。移行環境の権限DDLと分けて扱う。
    install = "app.migrate.install_catalog_sample"
    operations[install] = {
        "scope": "配備時の初期登録",
        "reason": "初回登録だけが商品と公開版と監査を追加する",
        "tests": ["packages/backend/tests/test_migrate.py::test_catalog_sample_is_installed_once"],
    }
    register(install, [install], install)
    for function, reason, test in (
        (
            "api_auth.authorizer.authorize_event",
            "API Gatewayの拒否で、既知の商品の監査と呼出履歴だけを残す",
            "test_quint_cedar.py::test_invocation_permissions_integration",
        ),
        (
            "sync_member_emails.sync",
            "管理コマンドは本人確認したプロフィールのメールと同期時刻だけを保存する",
            "test_operation_effects.py::test_directory_sync_commits_only_verified_changes",
        ),
    ):
        operations[function] = {
            "scope": "HTTP外の永続化",
            "reason": reason,
            "tests": ["packages/backend/tests/" + test],
        }
        register(function, [function], function)
    ddl = {
        "app.migrate.migrate": "DSQLでのロール作成・権限付与は移行Lambda試験で検査",
        "tsugite_db.migration_indexes.ensure_dsql_index": "DSQLの非同期索引DDLは移行試験で検査",
    }
    for function in sorted(index.functions.keys() - reached):
        local = index.inspect(function)
        writes = sorted(
            (table, verb) for kind, table, verb, *_ in local.effects if kind == "SQL" and verb != "R"
        )
        if writes or (local.unresolved and function not in ddl):
            raise ValueError(f"未登録の永続化経路 {function}: {writes or local.unresolved}")
    return operations, ddl


def storage():
    """空の一時DBを先端まで進めてORM・Quint・物理カタログ・移行対象を独立に収集する。"""
    import sqlalchemy as sa
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from tsugite_db.design_names import design_tables
    from tsugite_db.session import engine

    from packages.database.tests.test_table_migrations import assert_schema_contract, contracts, schema
    from tests.formal.tables.changes import referenced_tables

    cfg = Config("packages/database/alembic.ini")
    scripts = ScriptDirectory.from_config(cfg)
    with TemporaryDirectory() as work, patch.dict(os.environ, {"DATABASE_URL": f"sqlite:///{work}/db"}):
        os.environ.pop("DSQL_HOST", None)
        os.environ.pop("AWS_LAMBDA_FUNCTION_NAME", None)
        engine.cache_clear()
        reference = sa.create_engine("sqlite://")
        try:
            command.upgrade(cfg, "head")
            tables = schema(engine())
            assert_schema_contract(tables, contracts(), int(scripts.get_current_head()))
            metadata = sa.MetaData()
            for table, _ in design_tables():
                table.to_metadata(metadata)
            metadata.create_all(reference)
            if schema(reference) != tables:
                raise ValueError("ORMと移行済みDBカタログが一致しません")
        finally:
            reference.dispose()
            engine().dispose()
            engine.cache_clear()
    revisions = {}
    for revision in scripts.walk_revisions():
        source = Path(revision.path)
        targets = referenced_tables(ast.parse(source.read_bytes()), set(tables))
        if not targets or revision.revision in revisions:
            raise ValueError(f"{revision.revision}: 移行対象が不明または版が重複しています")
        revisions[revision.revision] = {
            "file": str(source.relative_to(ROOT)),
            "tables": sorted(targets | {"alembic_version"}),
        }
    return tables, revisions


def scope():
    from packages.tools.design.formal_case_model import CASES
    from packages.tools.design.requirement_model import REQUIREMENTS

    operations, ddl = persistence()
    tables, revisions = storage()
    cases = collect_tests()
    commit = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], capture_output=True, text=True)
    links = [
        f"{r.identifier}/{p.key}/{t}"
        for r in REQUIREMENTS
        for p in r.conditions
        for observation in p.observations
        for t in observation.targets
    ]
    if any(count != 1 for count in Counter(links).values()):
        raise ValueError("受入条件の観測先が重複しています")
    return {
        "commit": commit.stdout.strip(),
        "requirements": [r.identifier for r in REQUIREMENTS],
        "conditions": [f"{r.identifier}/{p.key}" for r in REQUIREMENTS for p in r.conditions],
        "claims": links,
        "models": sorted(CASES),
        "operations": operations,
        "external_ddl": ddl,
        "tables": tables,
        "revisions": revisions,
        "tests": cases,
        "assertions": assertion_counts(cases),
    }


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    if sys.argv[1] == "collect":
        collect_suite(sys.argv[2])
    else:
        Path(sys.argv[1]).write_text(json.dumps(scope(), ensure_ascii=False, sort_keys=True) + "\n")
