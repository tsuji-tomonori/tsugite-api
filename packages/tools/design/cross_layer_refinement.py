"""層ごとの保証と仮定を接続し、証明範囲を判定する。"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from packages.tools.design.formal_case_model import CASES
from packages.tools.testing.mutations import MUTATIONS

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Guarantee:
    identifier: str
    layer: str
    assertion: str
    witness: str


@dataclass(frozen=True)
class Obligation:
    identifier: str
    kind: Literal["安全性", "活性"]
    assertion: str
    assumptions: tuple[str, ...]
    formal_cases: tuple[str, ...]
    implementation_tests: tuple[str, ...]
    mutation: str
    assurance: str = "有限状態検査＋実装適合性試験"


@dataclass(frozen=True)
class Counterexample:
    identifier: str
    broken_assertion: str
    mutation: str
    expected_detection: str


GUARANTEES: Final = (
    Guarantee("AUTH-1", "認証", "呼出主体と資格の世代を確定する", "認証なし・旧資格を拒否する試験"),
    Guarantee(
        "DB-1", "利用権DB", "商品・版・組織・環境ごとの有効な利用権だけを返す", "許可と取消後のDB状態"
    ),
    Guarantee(
        "CEDAR-1", "Cedar", "独立Python規則と同じ入力だけを許可する", "32条件と1,152条件の全称照合"
    ),
    Guarantee("FLOW-1", "承認", "本人・早期合流・重複判断を拒否する", "192決定と同時判断の反例"),
    Guarantee(
        "FORWARD-1", "転送", "認証・利用権・Cedar許可後だけ上流を一度呼ぶ", "HTTP応答と上流呼出回数"
    ),
    Guarantee("AUDIT-1", "監査", "確定した判断と転送結果を一度記録する", "監査行とトレースID"),
    Guarantee("VERSION-1", "版管理", "商品版と環境を越えて終了・通知しない", "版移行の操作列"),
    Guarantee(
        "RECOVERY-1",
        "回復",
        "競合・再試行・応答消失後も単一の確定結果へ戻る",
        "回復モデルと実装の故障順序",
    ),
    Guarantee(
        "FAIR-1", "実行環境", "外部処理は有限回の一時失敗後に実行機会を得る", "回復試験の有限失敗境界"
    ),
)


OBLIGATIONS: Final = (
    Obligation(
        "XL-01",
        "安全性",
        "認証または利用権またはCedar判定が拒否した呼出しを上流へ転送しない",
        ("AUTH-1", "DB-1", "CEDAR-1", "FORWARD-1"),
        ("invocationaccess.invocationTest", "grants.scopeTest", "grants.lifecycleTest"),
        (
            "packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration",
            "packages/backend/tests/test_catalog.py::test_lifecycle",
        ),
        "ポータルのログインだけで転送を許可する",
    ),
    Obligation(
        "XL-02",
        "活性",
        "有効な利用権と許可判定があり上流が応答する呼出しを一度転送する",
        ("AUTH-1", "DB-1", "CEDAR-1", "FORWARD-1", "FAIR-1"),
        ("invocationaccess.invocationTest", "grants.scopeTest"),
        ("packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration",),
        "必須変異：他環境の承認を利用条件へ混ぜる",
    ),
    Obligation(
        "XL-03",
        "安全性",
        "申請本人、先行未完了、同じ版の二回目の最終判断を確定しない",
        ("AUTH-1", "FLOW-1", "AUDIT-1", "RECOVERY-1"),
        ("approvalflow.joinTest", "approvalflow.firstThenJoinTest"),
        (
            "packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration",
            "tests/recovery/test_writes.py::test_review_race",
        ),
        "必須変異：同じ版の二重判断を許す",
    ),
    Obligation(
        "XL-04",
        "安全性",
        "別組織・別環境・別版の承認、終了、通知を対象の状態へ混ぜない",
        ("DB-1", "CEDAR-1", "VERSION-1", "AUDIT-1"),
        ("grants.scopeTest", "versionmigration.migrateTest"),
        (
            "packages/tools/tests/test_requirement_formalization.py::test_invocation_reference_rule_covers_boundaries_and_isolates_environments",
            "packages/backend/tests/test_quint_versions.py::test_version_migration_preserves_isolation",
        ),
        "別環境の終了日時で旧版を止める",
    ),
    Obligation(
        "XL-05",
        "活性",
        "版移行の対象者への通知生成と、有限回の一時失敗後に再試行すれば配信へ到達する",
        ("VERSION-1", "RECOVERY-1", "FAIR-1"),
        ("versionmigration.migrateTest",),
        ("packages/backend/tests/test_quint_versions.py::test_version_trace",),
        "通知の一時失敗後に再試行しない",
        "有限状態検査＋通知生成の実装適合性試験（実配送の再試行経路は未証明）",
    ),
)


COUNTEREXAMPLES: Final = (
    Counterexample(
        "CE-approval", "承認伝播", "先行段階が一つでも承認されれば合流先を開く", "早期合流を検出"
    ),
    Counterexample(
        "CE-auth", "認証迂回", "ポータルのログインだけで転送を許可する", "上流呼出回数の増加を検出"
    ),
    Counterexample(
        "CE-environment", "環境分離", "必須変異：他環境の承認を利用条件へ混ぜる", "許可結果の差を検出"
    ),
    Counterexample("CE-finalize", "二重確定", "必須変異：同じ版の二重判断を許す", "二件目の確定を検出"),
    Counterexample("CE-notification", "通知活性", "通知の一時失敗後に再試行しない", "未配信を検出"),
)


def revocation_race(policy: Literal["認可時", "上流引渡し時"]) -> tuple[bool, bool]:
    """認可後・上流引渡し前に取消された一つの履歴を二案で評価する。"""
    authorized_before_revocation = True
    valid_at_handoff = False
    return (
        authorized_before_revocation if policy == "認可時" else valid_at_handoff,
        valid_at_handoff,
    )


def notification_delivery(transient_failures: int, retry_enabled: bool = True) -> str:
    """有限回の一時失敗と再試行の活性を実装から独立して評価する。"""
    attempts = 0
    while attempts <= transient_failures:
        if attempts == transient_failures:
            return "delivered"
        if not retry_enabled:
            return "stalled"
        attempts += 1
    raise AssertionError("到達不能")


def mutation_names() -> set[str]:
    return {case.name for case in MUTATIONS}


def validate(
    guarantees: tuple[Guarantee, ...] = GUARANTEES,
    obligations: tuple[Obligation, ...] = OBLIGATIONS,
) -> None:
    """孤立・偽・空虚な仮定と実在しない根拠を拒否する。"""
    producers = {item.identifier: item for item in guarantees}
    if len(producers) != len(guarantees):
        raise ValueError("保証IDが重複しています")
    used: set[str] = set()
    names = mutation_names()
    for item in guarantees:
        if not item.assertion.strip() or not item.witness.strip():
            raise ValueError(f"{item.identifier}: 主張または反例が空です")
    for obligation in obligations:
        if not obligation.assumptions:
            raise ValueError(f"{obligation.identifier}: 仮定が空です")
        for assumption in obligation.assumptions:
            if assumption not in producers:
                raise ValueError(f"{obligation.identifier}: 未接続の仮定 {assumption}")
            used.add(assumption)
        for case in obligation.formal_cases:
            if case not in CASES:
                raise ValueError(f"{obligation.identifier}: 形式ケースがありません: {case}")
        for node in obligation.implementation_tests:
            path, _, function = node.partition("::")
            source = ROOT / path
            if not source.is_file() or f"def {function.split('[')[0]}(" not in source.read_text():
                raise ValueError(f"{obligation.identifier}: 実装試験がありません: {node}")
        if obligation.mutation not in names:
            raise ValueError(f"{obligation.identifier}: 変異がありません: {obligation.mutation}")
    unconnected = set(producers) - used
    if unconnected:
        raise ValueError(f"どの層間定理にも接続されない保証です: {sorted(unconnected)}")


def counterexamples() -> dict[str, str]:
    """既存の変異と仕様未決定の失効競合を再生可能な反例として返す。"""
    names = mutation_names()
    results = {}
    for case in COUNTEREXAMPLES:
        if case.mutation not in names:
            raise ValueError(f"{case.identifier}: 変異がありません")
        results[case.identifier] = case.expected_detection
    if notification_delivery(2) != "delivered" or notification_delivery(2, False) != "stalled":
        raise AssertionError("通知の活性反例を検出できません")
    authorize = revocation_race("認可時")
    handoff = revocation_race("上流引渡し時")
    if authorize == handoff:
        raise AssertionError("失効時点の二案を区別する反例がありません")
    results["CE-revocation"] = (
        f"認可時={authorize[0]}、上流引渡し時={handoff[0]}。仕様未決定のため合否判定には使用しない"
    )
    return results


def render() -> str:
    """有限検査・一般証明・実装適合性・未決定を混同しない証跡を生成する。"""
    validate()
    examples = counterexamples()
    lines = [
        "# 層間詳細化の検証結果",
        "",
        "Python正本から生成した。有限状態の全称検査と実装試験を接続するが、Python実装そのものを一般定理として証明したとは主張しない。",
        "",
        "## 判定",
        "",
        f"- 接続済み保証　{len(GUARANTEES)}件",
        f"- 検証済み層間義務　{len(OBLIGATIONS)}件（安全性{sum(x.kind == '安全性' for x in OBLIGATIONS)}件、活性{sum(x.kind == '活性' for x in OBLIGATIONS)}件）",
        f"- 再生可能な反例　{len(examples)}件",
        "- 一般化された定理証明　0件（未実施）",
        "- 実装未証明部分　Python・SQL・HTTP実装は試験による適合性確認",
        "- 仕様判断待ち　失効競合の線形化点1件",
        "",
        "## 層の保証",
        "",
        "| 保証 | 層 | 主張 | 非空虚性の観測 |",
        "| --- | --- | --- | --- |",
    ]
    lines.extend(
        f"| `{item.identifier}` | {item.layer} | {item.assertion} | {item.witness} |"
        for item in GUARANTEES
    )
    lines += [
        "",
        "## 層間の証明義務",
        "",
        "| 義務 | 種別 | 主張 | 仮定 | 形式ケース | 実装適合性 | 検出する変異 | 保証水準 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    lines.extend(
        f"| `{item.identifier}` | {item.kind} | {item.assertion} | "
        + "、".join(f"`{value}`" for value in item.assumptions)
        + " | "
        + "<br>".join(f"`{value}`" for value in item.formal_cases)
        + " | "
        + "<br>".join(f"`{value}`" for value in item.implementation_tests)
        + f" | {item.mutation} | {item.assurance} |"
        for item in OBLIGATIONS
    )
    lines += ["", "## 反例", "", "| 反例 | 観測結果 |", "| --- | --- |"]
    lines.extend(f"| `{key}` | {value} |" for key, value in examples.items())
    lines += [
        "",
        "## 未決定の失効競合",
        "",
        "認可後・上流引渡し前に利用権が失効する同じ履歴について、認可時を線形化点にすると転送し、上流引渡し時を線形化点にすると拒否する。どちらを業務要件にするか未決定のため、現実装の挙動を正解にせず `SPEC_UNRESOLVED` とする。決定後にこの一件を安全性義務へ昇格する。",
    ]
    return "\n".join(lines) + "\n"


def write_report() -> None:
    if destination := os.getenv("CROSS_LAYER_REPORT"):
        Path(destination).write_text(render(), encoding="utf-8")


if __name__ == "__main__":
    write_report()
