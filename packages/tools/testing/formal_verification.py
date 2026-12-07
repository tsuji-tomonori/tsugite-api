"""形式ケースの再生証跡と必須変異の検出範囲を照合する。"""

import argparse
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

from packages.tools.design.formal_case_generation import GeneratedCase, generate_cases
from packages.tools.testing.mutations import MUTATIONS

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class MutationObligation:
    """必須の非等価変異と、検出結果の分類。"""

    category: str
    mutation: str


@dataclass(frozen=True)
class Coverage:
    """再生証跡から確定した検証範囲。"""

    cases: int
    replay_targets: int
    domains: int
    states: int
    proof_models: int
    mutations: int
    commit: str
    errors: tuple[str, ...]


MUTATION_OBLIGATIONS = (
    MutationObligation("承認条件削除", "必須変異：承認条件を削除する"),
    MutationObligation("Cedar過剰権限", "必須変異：Cedarの管理者権限を全利用者へ広げる"),
    MutationObligation("DB制約除去", "必須変異：DBの一意制約を除去する"),
    MutationObligation("他環境利用", "必須変異：他環境の承認を利用条件へ混ぜる"),
    MutationObligation("拒否時更新", "必須変異：取消後も承認状態を残す"),
    MutationObligation("期限境界", "必須変異：期限後の結果を確定する"),
    MutationObligation("二重履歴", "必須変異：同じ版の二重判断を許す"),
)


def formal_models(root: Path = ROOT) -> tuple[Path, ...]:
    """必須VerifyがTLCで検査するモデルを決定的に列挙する。"""
    base = root / "tests/formal"
    return tuple(
        sorted(
            path
            for pattern in ("*.qnt", "compositions/*.qnt", "recovery/*.qnt")
            for path in base.glob(pattern)
        )
    )


def proof_log_name(model: Path, root: Path = ROOT) -> str:
    """同名モデルを上書きしない証明ログ名を返す。"""
    relative = model.relative_to(root / "tests/formal").with_suffix("").as_posix()
    return relative.replace("/", "-") + ".log"


def _properties(case: ElementTree.Element) -> dict[str, list[str]]:
    result: dict[str, list[str]] = defaultdict(list)
    for prop in case.findall("./properties/property"):
        result[prop.get("name", "")].append(prop.get("value", ""))
    return result


def _successful(case: ElementTree.Element) -> bool:
    return all(case.find(tag) is None for tag in ("skipped", "failure", "error"))


def _has_assertion(values: dict[str, list[str]]) -> bool:
    return bool(values.get("assertion"))


def _current_commit(values: dict[str, list[str]], commit: str) -> bool:
    return values.get("formal_implementation_sha") == [commit]


def _expected_nodes(cases: tuple[GeneratedCase, ...], root: Path) -> dict[str, GeneratedCase]:
    from packages.tools.testing.requirement_evidence import replay_functions

    drivers = replay_functions(root)
    return {
        f"{driver}[{case.identifier}]": case for case in cases for driver in drivers.get(case.domain, ())
    }


def _mutation_errors(root: Path) -> list[str]:
    by_name = defaultdict(list)
    for mutation in MUTATIONS:
        by_name[mutation.name].append(mutation)
    errors = []
    for obligation in MUTATION_OBLIGATIONS:
        matches = by_name[obligation.mutation]
        if len(matches) != 1:
            errors.append(f"{obligation.category}: 必須変異を一意に特定できません")
            continue
        mutation = matches[0]
        if mutation.layer != "formal-verification":
            errors.append(f"{obligation.category}: 必須変異層が不正です")
        if (
            not (root / mutation.source).is_file()
            or not (root / mutation.test.partition("::")[0]).is_file()
        ):
            errors.append(f"{obligation.category}: 変異元または検出テストがありません")
    return errors


def validate(
    report: Path,
    *,
    commit: str,
    root: Path = ROOT,
    proof_dir: Path | None = None,
) -> Coverage:
    """再生JUnitをPython正本、実装SHA、証明ログ、必須変異と照合する。"""
    from packages.tools.testing.requirement_evidence import replay_functions

    plans = generate_cases(root=root)
    expected = _expected_nodes(plans, root)
    errors = _mutation_errors(root)
    try:
        xml = ElementTree.parse(report)
    except (OSError, ElementTree.ParseError) as exc:
        return Coverage(
            len(plans),
            len(expected),
            len({p.domain for p in plans}),
            sum(len(p.steps) for p in plans),
            len(formal_models(root)),
            len(MUTATION_OBLIGATIONS),
            commit,
            (f"再生JUnitを読み込めません: {exc}", *errors),
        )

    actual: dict[str, list[ElementTree.Element]] = defaultdict(list)
    for case in xml.iter("testcase"):
        values = _properties(case)
        if values.get("formal_case_id"):
            nodes = values.get("nodeid", [])
            actual[nodes[0] if len(nodes) == 1 else ""].append(case)

    missing_nodes = sorted(set(expected) - set(actual))
    if missing_nodes:
        errors.append(f"再生先の欠落があります: {len(missing_nodes)}件")

    for node, plan in expected.items():
        records = actual.get(node, [])
        if len(records) != 1:
            if len(records) > 1:
                errors.append(f"{node}: 再生証跡が重複しています")
            continue
        case = records[0]
        values = _properties(case)
        if values.get("formal_case_id") != [plan.identifier] or not node.endswith(
            f"[{plan.identifier}]"
        ):
            errors.append(f"{node}: 無関係な形式ケースへ付け替えられています")
        if not _successful(case):
            errors.append(f"{node}: 成功していない再生結果です")
        if not _has_assertion(values):
            errors.append(f"{node}: 実行したアサーションがありません")
        if len(values.get("observation", [])) != len(plan.steps) - 1:
            errors.append(f"{node}: 各操作直後の観測が揃っていません")
        if values.get("formal_exploration") != [f"named-trace:{len(plan.steps)}/{len(plan.steps)}"]:
            errors.append(f"{node}: 操作列が途中で打ち切られています")
        metadata = {
            "formal_seed": str(plan.seed),
            "formal_model_sha": plan.model_sha,
            "formal_expected_sha": plan.expected_sha,
        }
        for name, expected_value in metadata.items():
            if values.get(name) != [expected_value]:
                errors.append(f"{node}: {name} がPython正本と一致しません")
        if not _current_commit(values, commit):
            errors.append(f"{node}: 古い実装コミットの証跡です")

    drivers = replay_functions(root)
    for node in sorted(set(actual) - set(expected)):
        records = actual[node]
        if len(records) != 1:
            errors.append(f"{node}: 探索証跡が重複しています")
            continue
        case = records[0]
        values = _properties(case)
        identifiers = values.get("formal_case_id", [])
        sampled = re.fullmatch(
            r"([a-z][a-z0-9_]*).*\.seed([0-9]+)-[0-9]+", identifiers[0] if len(identifiers) == 1 else ""
        )
        domain = sampled.group(1) if sampled else ""
        driver = node.partition("[")[0]
        if (
            not sampled
            or driver not in drivers.get(domain, ())
            or not node.endswith(f"[{identifiers[0]}]")
        ):
            errors.append(f"{node}: Python正本に接続しない探索ケースです")
            continue
        if not _successful(case):
            errors.append(f"{node}: 成功していない探索結果です")
        if not _has_assertion(values):
            errors.append(f"{node}: 探索で実行したアサーションがありません")
        if values.get("formal_seed") != [sampled.group(2)]:
            errors.append(f"{node}: 探索seedがケースIDと一致しません")
        model_sha = sha256((root / "tests/formal" / f"{domain}.qnt").read_bytes()).hexdigest()
        if values.get("formal_model_sha") != [model_sha]:
            errors.append(f"{node}: 探索モデルSHAがPython正本と一致しません")
        expected_sha = values.get("formal_expected_sha", [])
        if len(expected_sha) != 1 or re.fullmatch(r"[0-9a-f]{64}", expected_sha[0]) is None:
            errors.append(f"{node}: 探索期待値SHAが不正です")
        exploration = values.get("formal_exploration", [])
        match = re.fullmatch(r"named-trace:([0-9]+)/\1", exploration[0] if len(exploration) == 1 else "")
        if match is None or int(match.group(1)) < 2:
            errors.append(f"{node}: 探索操作列が途中で打ち切られています")
        elif len(values.get("observation", [])) != int(match.group(1)) - 1:
            errors.append(f"{node}: 探索の各操作直後の観測が揃っていません")
        if not _current_commit(values, commit):
            errors.append(f"{node}: 古い実装コミットの探索証跡です")

    models = formal_models(root)
    if proof_dir is not None:
        missing_logs = [
            proof_log_name(model, root)
            for model in models
            if not (proof_dir / proof_log_name(model, root)).is_file()
        ]
        if missing_logs:
            errors.append(f"証明ログが不足しています: {len(missing_logs)}件")

    return Coverage(
        len(plans),
        sum(len(records) for records in actual.values()),
        len({plan.domain for plan in plans}),
        sum(len(plan.steps) for plan in plans),
        len(models),
        len(MUTATION_OBLIGATIONS),
        commit,
        tuple(errors),
    )


def render(coverage: Coverage) -> str:
    """人が判断したい照合結果だけを生成証跡へ出す。"""
    lines = [
        "# 形式検証の実行・検出力",
        "",
        f"対象コミット　`{coverage.commit}`",
        "",
        "## 判定",
        "",
        f"- Python正本の形式ケース　{coverage.cases}件",
        f"- 単体・結合を含む実装再生先　{coverage.replay_targets}件",
        f"- 対象領域　{coverage.domains}領域",
        f"- 各操作直後に照合する状態　{coverage.states}状態",
        f"- 有限モデル検査　{coverage.proof_models}モデル",
        f"- 必須非等価変異　{coverage.mutations}種",
        "",
        "全再生先でケースID、固定seed、モデルSHA、期待値SHA、実装SHA、操作列完走、操作直後の観測、実行アサーションを照合する。",
        "等価変異は検出率の分母へ含めず、未判定・中断・skip・timeoutは成功として扱わない。",
        "",
        "## 必須非等価変異",
        "",
        "| 欠陥種別 | CIで注入する変異 |",
        "| --- | --- |",
        *(f"| {item.category} | {item.mutation} |" for item in MUTATION_OBLIGATIONS),
    ]
    if coverage.errors:
        lines.extend(["", "## 未検証・不一致", "", *(f"- {error}" for error in coverage.errors)])
    else:
        lines.extend(["", "## 未検証・不一致", "", "なし"])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--proof-dir", type=Path)
    parser.add_argument("--commit", default=os.getenv("GITHUB_SHA", "working-tree"))
    args = parser.parse_args()
    coverage = validate(args.report, commit=args.commit, proof_dir=args.proof_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(coverage), encoding="utf-8", newline="\n")
    for error in coverage.errors:
        print(error, file=sys.stderr)
    return int(bool(coverage.errors))


if __name__ == "__main__":
    sys.exit(main())
