"""Issueに対応する失敗の解消と、同時に実行した成功ケースの維持をJUnitから判定する。"""

import argparse
import re
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree


def failure_observation(case: ElementTree.Element) -> str | None:
    failure = case.find("failure")
    if failure is None:
        return None
    message = failure.get("message", "").partition("\n")[0]
    match = re.fullmatch(r"AssertionError: \[([A-Za-z0-9][A-Za-z0-9_.-]*)\](?: .*)?", message)
    return match[1] if match else None


def outcomes(report: Path, observations: dict[str, str] | None = None) -> dict[str, str]:
    results = {}
    for case in ElementTree.parse(report).iter("testcase"):
        nodes = case.findall("properties/property[@name='nodeid']")
        if len(nodes) != 1 or not (node := nodes[0].get("value")) or node in results:
            raise ValueError(f"{report}: テストを一意に識別できません ({case.get('name')})")
        results[node] = next(
            (tag for tag in ("error", "skipped", "failure") if case.find(tag) is not None), "pass"
        )
        if observations and node in observations and results[node] == "failure":
            if failure_observation(case) != observations[node]:
                results[node] = "failure（観測点不一致）"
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
        nargs="+",
        required=True,
        metavar="値",
        help="番号 nodeid [観測点ID]。観測点を指定した場合は AssertionError: [ID] を照合する",
    )
    args = parser.parse_args(argv)
    try:
        observations: dict[str, str] = {}
        links = []
        for link in args.issue:
            if len(link) not in (2, 3):
                raise ValueError("--issue は番号 nodeid [観測点ID] の順に指定してください")
            number, node = link[:2]
            links.append([number, node])
            if len(link) == 3:
                marker = link[2]
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", marker):
                    raise ValueError(f"観測点IDが不正です: {marker}")
                if observations.setdefault(node, marker) != marker:
                    raise ValueError(f"{node}: 同じ失敗に異なる観測点が指定されています")
        before = outcomes(args.baseline, observations)
        feedback = evaluate(before, outcomes(args.candidate), links)
    except (ValueError, OSError, ElementTree.ParseError) as exc:
        parser.error(str(exc))
    if feedback:
        print("\n".join(feedback))
        return 1
    for number, node in links:
        reason = observations.get(node, "結果種別のみ照合")
        print(f"#{number} {node}: failure → pass ({reason})")
    print(f"JUnit: {args.baseline} → {args.candidate}")
    print(f"回帰確認: {sum(value == 'pass' for value in before.values())}件の成功を維持")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
