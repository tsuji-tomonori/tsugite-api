"""競合の実装再生の応答・取引差分・副作用を同じコミットの操作列と照合する。"""

import argparse
import json
import subprocess
from pathlib import Path
from xml.etree import ElementTree

from packages.tools.design.obligation_trace import ADMIN, HANDOFF
from tests.recovery.contracts import CASES, states
from tests.recovery.schedules import PHASES, SCHEDULES, outcomes


def check_row(name, row):
    kind, order = SCHEDULES[name]
    trace = states(f"interleavings.{name}Test")
    last = trace[-1]
    expected = outcomes(trace)
    if row["order"] != order or row["codes"] != expected or row["notifications"] != 0:
        raise ValueError(f"{name}: 操作順・応答・通知の不一致")
    if not row["committed"] and not row["afterRetry"]:
        raise ValueError(f"{name}: 取引差分がありません")
    if kind == "invoke":
        if (
            row["simulated40001"] != last["failures"]
            or row["forwarded"] != last["forwarded"]
            or row["reservationAttempts"] != last["failures"] + last["forwarded"]
            or row["checks"] != 1 + min(4, 1 + last["failures"])
        ):
            raise ValueError(f"{name}: 再認可・再試行・転送が一致しません")
        actions = {"invoke.start": 1, "invoke.end": 1} if last["forwarded"] else {"invoke.denied": 1}
        if expected[1]:
            actions["revoke"] = 1
    else:
        if row["readVersion"] <= 0:
            raise ValueError(f"{name}: 読取版がありません")
        if kind == "role":
            actions = {"admin.revoke" if expected[0] == 200 else "member.delete": 1}
        elif kind == "review":
            actions = {"step.approve": 2, "approve": 1}
        else:
            actions = {"unit.transfer": 1, "revoke": 1}
    if row["actions"] != actions:
        raise ValueError(f"{name}: 確定した監査と操作が不一致です")


def collect(report, commit):
    results = {}
    expected = {CASES[f"interleavings.{name}Test"][0]: name for name in SCHEDULES}
    for item in ElementTree.parse(report).iter("testcase"):

        def values(name):
            return [p.get("value") for p in item.findall(f"properties/property[@name='{name}']")]

        if len(values("nodeid")) != 1:
            raise ValueError("テストが一意に定まりません")
        node = values("nodeid")[0]
        if node not in expected:
            if values("interleaving"):
                raise ValueError(f"{node}: 未登録の競合試験です")
            continue
        name = expected[node]
        if (
            values("source_commit") != [commit]
            or name in results
            or len(values("interleaving")) != 1
            or any(item.find(tag) is not None for tag in ("error", "failure", "skipped"))
        ):
            raise ValueError(f"{node}: 実行記録のSHA・重複・成否が不正です")
        row = json.loads(values("interleaving")[0])
        if row["case"] != name:
            raise ValueError(f"{node}: 競合の取り違えです")
        check_row(name, row)
        results[name] = {**row, "test": node}
    if results.keys() != SCHEDULES.keys():
        raise ValueError(f"競合の未実行 {sorted(SCHEDULES.keys() - results.keys())}")
    return {"commit": commit, "results": results}


def link(report, commit, reverse, claims):
    if report["commit"] != commit or report["results"].keys() != SCHEDULES.keys():
        raise ValueError("競合の実行対象かコミットが異なります")
    targets = {
        "role": ADMIN.case,
        "review": "usagereview.orderedTest",
        "move": "test_project_transfer",
        "invoke": HANDOFF.case,
    }
    for name, row in report["results"].items():
        check_row(name, row)
        key = "interleavings." + name + "Test"
        target = targets[SCHEDULES[name][0]]
        observed = {k for k, c in claims.items() if c["target"] == target}
        if not observed or row["case"] != name or (row["test"],) != CASES[key]:
            raise ValueError(f"{name}: 競合と主張が不一致です")
        row["claims"] = sorted(
            observed | {k for k, c in claims.items() if c["target"] == "test_interleaving_evidence"}
        )
        for ref in (
            key,
            "tests/formal/recovery/interleavings.qnt",
            "tests/recovery/schedules.py",
            "tests/recovery/interleaving_evidence.py",
            row["test"],
            row["test"].partition("::")[0],
        ):
            reverse[ref] = sorted(set(reverse.get(ref, ())) | set(row["claims"]))
    return report


def publish(path, data):
    (path / "interleavings.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        "# 異なる操作の競合と再試行",
        "",
        f"対象 `{data['commit']}`　[接続別の応答、確定前後・再送後の行と列](interleavings.json)",
        "",
        "## 許容する結果と前提",
        "",
        "二接続の要求を0と1で示す。管理者は自己剥奪と他方の削除、承認は第1と第2の担当、移管は取消と移管、呼出は転送と取消の順。各数字で同じ接続を"
        + "・".join(PHASES)
        + "の順に一段進める。xは40001による確定の失敗。応答欄の0は要求なし。",
        "同じ版を読んでから、書込み直前で両方を止め、先行側を確定する。SQLiteの独立接続と楽観的排他を利用し、同じ版を再利用する側は409。通知の新規配信はない。",
        "管理者自身の剥奪と後継者の削除では必ず一人残す。並列の異なる承認では一方だけ確定し、応答消失を想定した再送を拒否。再読込し、担当権限が残っている場合に限り未完了の承認が進む。",
        "移管が先なら移管先で同じ承認版を取り消す。取消が先なら権限は移管せず、再送時に移管対象を決め直す。競合後の再送は競合相手が進み続けず、再度の認可・接続が成功する前提。",
        "取消が受信完了前または再認可前に確定した場合は403で転送しない。予約は初回を含め4回まで。失敗が続けば429で呼出元へ返す。40001は局所的な障害注入で、DSQLの実測ではない。",
        "最終認可・予約確定と外部送信・結果記録は非原子的。予約後に取り消した場合は上流への送信が1回起こり得る。応答消失時の上流の一度限りの処理は保証しない。上流は試験用の応答で代替する。",
        "",
        "## 操作順と結果",
        "",
        "| ケース | 順序 | 応答0 / 1 | 40001模擬 | 転送 | 監査 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, row in data["results"].items():
        actions = "、".join(f"{key} {count}" for key, count in row["actions"].items())
        codes = " / ".join(map(str, row["codes"]))
        lines.append(
            f"| {name} | {row['order']} | {codes} | {row.get('simulated40001', 0)} | {row.get('forwarded', 0)} | {actions} |"
        )
    lines.extend(
        [
            "",
            "## 再現手順",
            "",
            "```sh",
            "uv run --locked --all-packages python -m tests.recovery.verify",
            "uv run --locked --all-packages pytest -q tests/recovery/test_interleavings.py --junitxml=/tmp/interleavings.xml",
            "uv run --locked --all-packages python -m tests.recovery.interleaving_evidence /tmp/interleavings.xml /tmp/interleavings.json",
            "```",
            "",
        ]
    )
    (path / "interleavings.md").write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = collect(args.report, subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
    args.output.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"{len(data['results'])}件の操作順と確定結果を確認しました")


if __name__ == "__main__":
    main()
