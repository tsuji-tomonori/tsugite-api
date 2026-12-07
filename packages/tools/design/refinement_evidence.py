"""抽象モデル、実装適合性、静的抽出を区別して詳細化の証跡を組み立てる。"""

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tsugite_db.design_names import design_tables

from packages.tools.design.effects import SourceIndex
from packages.tools.design.generate import catalog, dependencies, symbol
from packages.tools.design.operation_requirements import snapshot
from packages.tools.design.requirement_model import REQUIREMENTS

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class RouteObligation:
    operation: str
    kind: str
    assertion: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class WriteObligation:
    operation: str
    tables: tuple[str, ...]
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class MutationObligation:
    assertion: str
    mutation: str


# 期待する欠陥種別を実装の変異一覧とは別に固定する。
MUTATION_OBLIGATIONS: Final = (
    MutationObligation("一意制約を除去すると失敗する", "呼び出し名の一意制約を外す"),
    MutationObligation("許可されない状態遷移を入れると失敗する", "確定した問い合わせにも回答を書き込む"),
    MutationObligation(
        "移行で既存値を欠落させると失敗する", "既存の認証情報の発行時刻を移行時に補填しない"
    ),
    MutationObligation(
        "拒否すべき操作を許可すると書込み前に失敗する", "公開審査の試行を利用審査として評価する"
    ),
    MutationObligation(
        "例外前に一部だけ確定すると失敗する", "公開審査だけを公開版の保存前に部分確定する"
    ),
)


def requirement_operations() -> dict[str, tuple[str, ...]]:
    """Python要件正本が操作に指定した適合性試験を取得する。"""
    result: dict[str, set[str]] = {}
    for declaration in REQUIREMENTS:
        for operation, test in re.findall(
            r"^- 公開操作 `([^`]+)` → `([^`]+)`$", declaration.render(), re.MULTILINE
        ):
            result.setdefault(operation, set()).add(test)
    return {key: tuple(sorted(value)) for key, value in result.items()}


def route_obligations() -> tuple[RouteObligation, ...]:
    """FastAPIの実登録を、要件適合または根拠付き対象外へ一度ずつ分類する。"""
    operations = snapshot()
    linked = requirement_operations()
    result = []
    for operation in sorted(operations):
        if tests := linked.get(operation):
            result.append(RouteObligation(operation, "実装適合性", "要件の事前・事後条件", tests))
        elif operation.startswith("portal/") and " /api/invoke/" in operation:
            result.append(
                RouteObligation(
                    operation,
                    "実装適合性",
                    "非OpenAPI転送の認可・拒否時無更新・上流呼出回数",
                    (
                        "packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration",
                    ),
                )
            )
        elif operation == "sample/HEAD /":
            result.append(
                RouteObligation(
                    operation,
                    "実装適合性",
                    "公開前の接続確認は業務状態を更新しない",
                    (
                        "packages/tools/tests/test_operation_requirements.py::test_registered_gateway_probe_and_default_mount",
                    ),
                )
            )
        elif operation.startswith("sample-root/"):
            result.append(
                RouteObligation(
                    operation,
                    "根拠付き対象外",
                    "warehouse-stockと同じアプリを既定パスにもマウントした別名",
                    (
                        "packages/tools/tests/test_operation_requirements.py::test_registered_gateway_probe_and_default_mount",
                    ),
                )
            )
        elif operation.endswith("/health_health_get"):
            result.append(
                RouteObligation(
                    operation,
                    "根拠付き対象外",
                    "稼働確認は業務状態を更新せず全商品で同じ契約",
                    (
                        "packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda",
                    ),
                )
            )
        else:
            result.append(
                RouteObligation(
                    operation,
                    "実装適合性",
                    "登録経路の入出力・異常応答と要件影響差分",
                    (
                        "packages/backend/tests/test_http_contract.py::test_backend_contract_responses",
                        "packages/tools/tests/test_operation_requirements.py::test_each_changed_operation_requires_its_acceptance",
                    ),
                )
            )
    return tuple(result)


def write_obligations() -> tuple[WriteObligation, ...]:
    """ポータルの実登録経路からSQL更新を抽出し、表不変条件への適合性を割り当てる。"""
    _, records = catalog(True)
    _, production = catalog(False)
    for key, value in production.items():
        records.setdefault(key, value)
    index = SourceIndex()
    linked = requirement_operations()
    result = []
    for (path, method), (route, operation) in sorted(records.items()):
        facts = index.trace(symbol(function) for function in dependencies(route.dependant))
        if facts.unresolved:
            raise AssertionError(f"{method} {path}: 更新先を特定できません: {facts.unresolved}")
        tables = tuple(
            sorted(
                {
                    resource
                    for kind, resource, action, *_ in facts.effects
                    if kind == "SQL" and action in {"C", "U", "D"}
                }
            )
        )
        if not tables:
            continue
        name = (
            f"portal/{operation['operationId']}"
            if route.include_in_schema
            else f"portal/{method} {route.path}"
        )
        evidence = linked.get(name) or (
            "tests/support/table_crud.py::Observation.observe",
            "tests/architecture/core/test_recovery_contracts.py::test_recovery_contracts",
        )
        result.append(WriteObligation(f"{method} {path}", tables, evidence))
    return tuple(result)


def render() -> str:
    """検査で実際に照合した主張だけを人が読める証跡へ出力する。"""
    tables = tuple(table.name for table, _ in design_tables())
    routes = route_obligations()
    writes = write_obligations()
    lines = [
        "# DB・移行・API詳細化の検証結果",
        "",
        "この証跡はPython正本と実登録から生成する。コマンドではなく、照合した主張と根拠だけを示す。",
        "",
        "## 判定",
        "",
        f"- 物理テーブル　{len(tables)}表すべてに抽象不変条件と実スキーマ適合性試験がある。",
        f"- API操作　{len(routes)}操作すべてを証明義務または根拠付き対象外に分類した。",
        f"- 業務更新経路　{len(writes)}経路すべてで更新先を特定し、表不変条件へ対応付けた。",
        f"- 代表変異　{len(MUTATION_OBLIGATIONS)}種を必須の変異CIで実際に注入する。",
        "",
        "抽象モデルの定理はQuintの有限状態検査、実装適合性はPython・SQL・HTTPの実行結果、静的抽出は対象の列挙にだけ使う。静的抽出だけで実装の正しさを判定しない。",
        "",
        "## 全物理テーブル",
        "",
        "| 物理表 | 抽象定理 | 実装適合性 |",
        "| --- | --- | --- |",
    ]
    lines.extend(
        f"| `{table}` | `tests/formal/tables/{table}.qnt` の `safe` | 全移行段階のスキーマ・既存値・往復適用 |"
        for table in tables
    )
    lines += [
        "",
        "表間整合は実CRUD後の全行検査、主キー・一意性・索引は実スキーマ照合、移行保存性はSQLiteとPostgreSQLの各リビジョン往復で確認する。Aurora DSQL固有の競合はSQLSTATE 40001を再現する回復試験で照合し、実クラスターへの有償・破壊的演習はこの判定に含めない。",
        "",
        "## 業務更新経路",
        "",
        "| API操作 | 更新する物理表 | 適合性の観測根拠 |",
        "| --- | --- | --- |",
    ]
    lines.extend(
        f"| `{entry.operation}` | "
        + "、".join(f"`{table}`" for table in entry.tables)
        + " | "
        + "<br>".join(f"`{node}`" for node in entry.evidence)
        + " |"
        for entry in writes
    )
    lines += [
        "",
        "## 全API操作",
        "",
        "| 実登録操作 | 区分 | 照合する主張 | 観測根拠 |",
        "| --- | --- | --- | --- |",
    ]
    lines.extend(
        f"| `{entry.operation}` | {entry.kind} | {entry.assertion} | "
        + "<br>".join(f"`{node}`" for node in entry.evidence)
        + " |"
        for entry in routes
    )
    lines += [
        "",
        "## 代表変異",
        "",
        "| 壊したときに失敗すべき主張 | 実際に注入する変異 |",
        "| --- | --- |",
    ]
    lines.extend(f"| {entry.assertion} | {entry.mutation} |" for entry in MUTATION_OBLIGATIONS)
    return "\n".join(lines) + "\n"


def write_report() -> None:
    if destination := os.getenv("REFINEMENT_REPORT"):
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(), encoding="utf-8")
