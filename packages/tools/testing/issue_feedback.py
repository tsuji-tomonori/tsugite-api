"""Issueに対応する失敗の解消と、同時に実行した成功ケースの維持をJUnitから判定する。"""

import argparse
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree


def outcomes(report: Path) -> dict[str, str]:
    results = {}
    for case in ElementTree.parse(report).iter("testcase"):
        nodes = case.findall("properties/property[@name='nodeid']")
        if len(nodes) != 1 or not (node := nodes[0].get("value")) or node in results:
            raise ValueError(f"{report}: テストを一意に識別できません ({case.get('name')})")
        results[node] = next(
            (tag for tag in ("error", "skipped", "failure") if case.find(tag) is not None), "pass"
        )
    if not results:
        raise ValueError(f"{report}: テストの実行記録がありません")
    return results


def evaluate(before: dict[str, str], after: dict[str, str], links: list[list[str]]) -> list[str]:
    issues: dict[str, set[str]] = defaultdict(set)
    for number, node in links:
        if not number.isascii() or not number.isdecimal() or int(number) < 1:
            raise ValueError(f"Issue番号が不正です: {number}")
        issues[node].add(f"#{number}")
    feedback = []
    if not any(result == "pass" for result in before.values()):
        feedback.append("回帰を判定するため、変更前に成功するケースも同時に実行してください")
    for node in sorted(before.keys() | after.keys() | issues.keys()):
        target = node in issues
        expected = "failure" if target else "pass"
        old, new = before.get(node, "missing"), after.get(node, "missing")
        if old != expected or new != "pass":
            source = "・".join(sorted(issues[node])) if target else "回帰確認"
            feedback.append(f"{source} {node}: {old} → {new} (必要な結果: {expected} → pass)")
    return feedback


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="変更前のpytest JUnit")
    parser.add_argument("candidate", type=Path, help="同じテストを実行した修正候補のJUnit")
    parser.add_argument(
        "--issue",
        action="append",
        nargs=2,
        required=True,
        metavar=("番号", "失敗ケースのnodeid"),
        help="同じ原因を調べる複数のIssueや失敗ケースは繰り返し指定する",
    )
    args = parser.parse_args(argv)
    try:
        before = outcomes(args.baseline)
        feedback = evaluate(before, outcomes(args.candidate), args.issue)
    except (ValueError, OSError, ElementTree.ParseError) as exc:
        parser.error(str(exc))
    if feedback:
        print("\n".join(feedback))
        return 1
    for number, node in args.issue:
        print(f"#{number} {node}: failure → pass")
    print(f"回帰確認: {sum(value == 'pass' for value in before.values())}件の成功を維持")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
