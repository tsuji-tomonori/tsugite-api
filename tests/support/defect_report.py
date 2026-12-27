"""必須欠陥の試行を要件別の主張・検査式・SQLから検索できるようにする。"""

import json
from pathlib import Path

from tests.support.defect_evidence import verify


def link_defects(report, commit, reverse, direct, scope):
    verify(report, commit)
    verification = direct[
        "tests/architecture/database/test_defect_evidence.py::test_required_defect_evidence"
    ]
    if not verification:
        raise ValueError("必須変異を検査する義務がありません")
    for name, row in report["results"].items():
        node = row["test"]
        if node not in scope["tests"]:
            raise ValueError(f"{name}: 欠陥の検出先が未収集です")
        linked = set(direct.get(node, ()))
        # 障害再生でのみ実行する試験は、既存の操作・実装の対応から影響先を引く。
        if not linked:
            if not node.startswith("tests/recovery/") or not reverse.get(row["source"]):
                raise ValueError(f"{name}: 対応する検証義務がありません")
            linked.update(reverse[row["source"]])
            row["link"] = "操作の実装から逆引きした影響先"
        else:
            row["link"] = "受入テストの直接の観測先"
        row["claims"] = sorted(linked | verification)
        check = row["assertion"]
        for ref in [
            "mutation " + name,
            node,
            "assert " + check["expression"],
            "assert " + row["observation"],
            check["file"],
            f"{check['file']}:{check['line']}",
            row["source"],
            "tests/support/defect_sql.py",
            "tests/support/defect_evidence.py",
            "tests/support/defect_report.py",
            *("SQL " + sql for pair in row["difference"] for sql in pair),
        ]:
            reverse[ref] = sorted(set(reverse.get(ref, ())) | linked | verification)
    return report


def publish_defects(path: Path, graph):
    report = graph["defects"]
    (path / "defects.json").write_text(json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n")
    count = len(report["results"])
    lines = [
        "# 業務上の必須欠陥と検出した検査式",
        "",
        f"実装 `{graph['commit']}`　{report['scope']}　必須非等価 {count}/{count} 件検出。",
        "同値・到達不能による除外、未判定、生存はいずれも0件。同値性の一般的な判定は扱わない。",
        "検査式を除く対照試験は分母に含めない。SQLの値は保存せず、実行文と取引終了時点の書込列を比較する。",
        "認可・再送の分岐はHTTP判定を観測する。DB制約と補填はSQLiteでの変異による確認に限る。",
        "",
        "[実行文と件数、対象と検査式の全記録](defects.json)",
        "",
        "```sh",
        "uv run --locked --all-packages python -m tests.support.defect_evidence /tmp/defects.json",
        "```",
        "",
    ]
    for name, row in report["results"].items():
        check = row["assertion"]
        lines.extend(
            [
                f"## {name}",
                "",
                f"変更元 `{row['source']}`　正常版 `{row['baseline']}`　欠陥版 `{row['outcome']}`",
                f"- `{row['test']}`",
                f"- {check['line']}行目　`[{row['observation']}] {check['expression']}`",
                f"- {row['link']}と検出力の検査　"
                + "、".join(f"[{k}]({k.partition('/')[0]}.md)" for k in row["claims"]),
                "",
            ]
        )
        if "without_assertion" in row:
            lines.extend([f"同じ欠陥で検査式を除去　`{row['without_assertion']}`", ""])
        for normal, actual in row["difference"]:
            lines.extend(["```diff", "- " + normal, "+ " + actual, "```", ""])
    (path / "defects.md").write_text("\n".join(lines) + "\n")
