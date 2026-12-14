"""受入条件と再生時の観測を結び、変更箇所からも検証義務を引けるようにする。"""

from collections import defaultdict
from dataclasses import dataclass

from packages.tools.design.cross_layer_refinement import OBLIGATIONS, ROOT
from packages.tools.design.formal_case_model import CASES
from packages.tools.design.requirement_formalization import formalizations
from packages.tools.testing.mutations import MUTATIONS
from packages.tools.testing.requirement_evidence import replay_functions


@dataclass(frozen=True)
class Claim:
    condition: str
    case: str
    table: str
    precondition: str
    success: str
    refusal: str
    assumptions: str
    assertions: tuple[str, ...]

    @property
    def identifier(self) -> str:
        return f"{self.condition}/{self.case}"


ADMIN = Claim(
    "REQ-066/AC-01",
    "administrators.handoverTest",
    "directory_tree",
    "登録済みの二人が同一セッションで権限を引き継ぐ",
    "付与・剥奪時のみ admin_roles の units と revision を変更し、監査を追加する",
    "最後の管理者の剥奪は409、一般利用者の変更は403。確定行は不変",
    "合成名簿を使用。逐次操作のため並行競合と外部名簿は対象外",
    ("result.status_code == state['response']", "me['admin'] == state[who]"),
)
HANDOFF = Claim(
    "REQ-027/AC-01",
    "grants.handoffTest",
    "access_rights",
    "最初の認可後、受信中に別セッションが利用権の取消を確定する",
    "取消側だけが対象行の status と revision を更新する",
    "最終確認で403。上流呼出し0回。拒否監査・呼出履歴・組織別集計だけを追加する",
    "上流はモック。最終確認より後の取消と送信済み処理は対象外",
    (
        "resp.status_code == step['response']",
        "upstream.call_count - before == int(step['forwarded'])",
        "(row['status'] if row else 'absent') == step['status']",
    ),
)
CLAIMS = (ADMIN, HANDOFF)


def bindings():
    """業務規則、再生関数、欠陥の定義を独立に収集する。"""
    policies = {item.identifier: item.targets for item in formalizations()}
    drivers = replay_functions(ROOT)
    result = {}
    for claim in CLAIMS:
        if claim.case not in policies.get(claim.condition, ()):
            raise ValueError(f"{claim.identifier}: 要件からQuintへの対応がありません")
        (driver,) = drivers[claim.case.split(".")[0]]
        node = f"{driver}[{claim.case}]"
        mutations = [m for m in MUTATIONS if m.test == node] or [
            m for m in MUTATIONS if m.test == driver
        ]
        if len(mutations) != 1 or node in result:
            raise ValueError(f"{claim.identifier}: 再生先と変異が一意に対応しません")
        result[node] = claim, mutations[0]
    return result


@dataclass(frozen=True)
class Statement:
    origin: str
    sql: str


@dataclass(frozen=True)
class Evidence:
    commit: str
    node: str
    steps: tuple[tuple[str, ...], ...]
    sources: frozenset[str]
    results: tuple[str | Statement, ...]


def report(commit: str, evidence: list[Evidence], changed: set[str], ddl: set[str]) -> str:
    expected = bindings()
    lines = [
        "",
        "## 受入条件から確定行と検査式をたどる",
        "",
        f"検証対象 `{commit}`。重点2条件を全件再生。SQLiteの実装試験で、一般定理の証明と本番実測は対象外。",
        "SQLはバインド値を除外。変更行は合成データの主キーと変更列で示す。",
        "",
    ]
    reverse = defaultdict(set)
    statements: dict[str, int] = {}
    if not expected:
        raise ValueError("検証対象が空です")
    for item in evidence:
        if item.node not in expected:
            raise ValueError(f"{item.node}: 重複または対象外の再生結果")
        claim, mutation = expected.pop(item.node)
        key = claim.identifier
        if item.commit != commit or not commit:
            raise ValueError(f"{key}: 実装SHAが一致しません")
        if not item.steps or not any(
            isinstance(line, Statement) and claim.table in line.sql for line in item.results
        ):
            raise ValueError(f"{key}: 実行結果がありません")
        start = 1 if claim == ADMIN else len(CASES[claim.case]) - 1
        if len(item.steps) != len(CASES[claim.case]) - start:
            raise ValueError(f"{key}: 操作数が一致しません")
        for index, checks in enumerate(item.steps, start):
            if missing := set(claim.assertions) - set(checks):
                raise ValueError(f"{key}: 操作{index}で未実行の検査式 {sorted(missing)}")
        if claim.table in ddl and f"tests/formal/tables/{claim.table}.qnt" not in changed:
            raise ValueError(f"{key}: {claim.table} のDDLに対応する表仕様の変更がありません")
        related = sorted(changed & item.sources)
        layers = [o.identifier for o in OBLIGATIONS if claim.case in o.formal_cases]
        lines += [
            f"### {key}",
            "",
            f"- 前提　{claim.precondition}",
            f"- 成功　{claim.success}",
            f"- 拒否　{claim.refusal}",
            f"- 仮定　{claim.assumptions}",
            f"- 有限モデル　`{claim.case.split('.')[0]}.safe`。層間義務　{', '.join(layers) or '管理者の単一領域内で完結'}",
            f"- 実装再生　`{item.node}`　成功",
            f"- 検出した変異　{mutation.name}",
            f"- 変更影響　{', '.join(related) or '直接の変更なし、全件照合'}",
            "",
        ]
        for value in (*item.sources, item.node, mutation.name, *layers):
            reverse[value].add(key)
        for line in item.results:
            if isinstance(line, Statement):
                value = f"`{line.origin}` → `{line.sql}`"
                number = statements.setdefault(value, len(statements) + 1)
                lines.append(f"  - [SQL {number}](#sql-{number})　`{line.origin}`")
            else:
                value = line.removeprefix("  - ")
                lines.append(line if line != value else f"- {line}")
            reverse[value].add(key)
        lines.append("")
    if expected:
        raise ValueError(f"検証対象の選択漏れ: {[c.identifier for c, _ in expected.values()]}")
    lines += ["## 変更箇所・SQL・検査式からの逆引き", ""]
    for value, keys in sorted(reverse.items()):
        if value in statements:
            continue
        if value.startswith(("packages/", "tests/")) and "::" not in value:
            value = f"[`{value}`](https://github.com/tsuji-tomonori/tsugite-api/blob/{commit}/{value})"
        lines.append(f"- {value} → {', '.join(sorted(keys))}")
    for value, number in statements.items():
        lines += ["", f"### SQL {number}", "", f"{value} → {', '.join(sorted(reverse[value]))}"]
    return "\n".join(lines) + "\n"
