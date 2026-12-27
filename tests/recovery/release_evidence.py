"""実行した新旧コード、DB版、再送と復元可能期間の記録を配備履歴と突き合わせる。"""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from xml.etree import ElementTree

from tests.recovery.contracts import CASES, states
from tests.recovery.releases import git, recorded_version, release_tags

EVIDENCE = {
    "releasepair.oldScreenTest": "screen_retries",
    "releasepair.redeployTest": "release_pairs",
    "releasepair.retirementTest": "retirement",
}


def check_pair(row, old, new):
    matrix = dict.fromkeys(("old/old", "new/old", "old/new", "new/new"), "起動・書込み")
    if old != new:
        matrix["new/old"] = "配備拒否・書込みなし"
    if (
        row["old"] != old
        or row["new"] != new
        or row["matrix"] != matrix
        or row["approval"] != [200, 409, 409]
        or row["revision"][0] <= 0
        or row["revision"] != [row["revision"][0], row["revision"][0] + 1]
        or row["approvedAudits"] != states("releasepair.redeployTest")[-1]["history"]
        or row["preserved"] != ["申請", "利用権", "承認根拠", "監査", "観測世代"]
        or int(old) < 29
        and not {"observation_generation", "trigger_request_id", "trigger_window"}
        <= set(row["newFields"])
        or row["restored"] == row["restarted"]
        or not all(re.fullmatch("[0-9a-f]{64}", row[k]) for k in ("restored", "restarted"))
    ):
        raise ValueError(f"{old}→{new}: 版の互換性、承認の再送または復元の記録が不一致です")


def verify(report, commit):
    if report["commit"] != commit or report["screen_retries"] != [[200, 409], [200, 409]]:
        raise ValueError("新旧の画面とAPIの再送結果または対象SHAが異なります")
    expected = [
        {key: state[key] for key in ("phase", "verified", "saved", "oldReadable")}
        for state in states("releasepair.retirementTest")[1:]
    ]
    if report["retirement"] != expected:
        raise ValueError("移送・照合・読取切替・廃止・復元の期間が不一致です")
    pairs = report["release_pairs"]
    base, deployed = pairs["base"], pairs["deployment"]
    if os.getenv("GITHUB_EVENT_NAME") == "pull_request":
        pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]
        if pr["base"]["sha"] != base or not deployed:
            raise ValueError("比較元または直前の配備記録がありません")
    if deployed:
        sha = deployed["merge"]
        if (
            not re.fullmatch("[a-f0-9]{40}", sha)
            or not isinstance(deployed["run"], int)
            or deployed["run"] < 1
        ):
            raise ValueError("配備元が不明です")
        subprocess.run(["git", "merge-base", "--is-ancestor", sha, base], check=True)
    tags = release_tags(deployed["merge"] if deployed else base)
    if pairs["results"].keys() != tags.keys():
        raise ValueError("公開タグとの組み合わせが不完全です")
    for name, tag in tags.items():
        row = pairs["results"][name]
        if row["tag"] != tag or row["commit"] != git("rev-parse", tag + "^{commit}"):
            raise ValueError(f"{name}: 公開元が異なります")
        check_pair(row, recorded_version(tag), recorded_version(commit))


def collect(path, commit):
    result = {"commit": commit}
    expected = {CASES[k][0]: v for k, v in EVIDENCE.items()}
    for case in ElementTree.parse(path).iter("testcase"):

        def values(key):
            return [p.get("value") for p in case.findall(f"properties/property[@name='{key}']")]

        nodes = values("nodeid")
        if len(nodes) != 1:
            raise ValueError("テストが一意ではありません")
        key = expected.get(nodes[0])
        recorded = [k for k in EVIDENCE.values() if values(k)]
        if not key and not recorded:
            continue
        if (
            not key
            or recorded != [key]
            or key in result
            or len(values(key)) != 1
            or values("source_commit") != [commit]
            or any(case.find(tag) is not None for tag in ("error", "failure", "skipped"))
        ):
            raise ValueError(f"{nodes[0]}: 切り戻しの試験結果が不正です")
        result[key] = json.loads(values(key)[0])
    if result.keys() != set(EVIDENCE.values()) | {"commit"}:
        raise ValueError("切り戻しの観測が不足しています")
    verify(result, commit)
    return result


def link(report, commit, reverse, claims):
    verify(report, commit)
    keys = {
        name
        for name, c in claims.items()
        if c["target"]
        in {"test_release_evidence", "test_interrupted_revision_matrix", "test_previous_deployment"}
    }
    if not keys:
        raise ValueError("切り戻しの検証義務がありません")
    report["claims"] = sorted(keys)
    for ref in (
        "tests/formal/recovery/releasepair.qnt",
        "tests/recovery/deployment.py",
        "tests/recovery/releases.py",
        "tests/recovery/release_evidence.py",
        "packages/backend/src/app/migrate.py",
        *(node for case in EVIDENCE for node in CASES[case]),
        *(CASES[case][0].partition("::")[0] for case in EVIDENCE),
        *(row["tag"] for row in report["release_pairs"]["results"].values()),
        *EVIDENCE,
    ):
        reverse[ref] = sorted(set(reverse.get(ref, ())) | keys)
    return report


def publish(path, report):
    data = report["release_pairs"]
    source = data["deployment"]
    origin = (
        f"配備元 `{source['merge']}`　[配備と配備後E2E](https://github.com/tsuji-tomonori/tsugite-api/actions/runs/{source['run']})"
        if source
        else "ローカルの公開タグ比較。配備履歴の参照なし。"
    )
    lines = [
        "# 切り戻しとDBの互換性",
        "",
        f"変更版 `{report['commit']}`　旧画面の比較元 `{data['base']}`",
        "",
        origin,
        "",
        "旧画面と新API、新画面と旧APIで同一の公開承認を再送。いずれも200の後に409、確定した監査は1件。",
        "実サーバーとSQLiteを使用。適用前のDB版が異なる場合は移行Lambdaの公開前検査で新版を止める。",
        "公開版の切り戻しではDBを戻さない。申請・利用権・監査・観測世代を保持し、再配備後に別の利用権も登録する。",
        "退避復元は別のDBで検査する。復旧点以降の申請は復元対象に含まれない。DSQL実機の復旧は未測定。",
        "",
        "[各組合せ・再送・版・復元の比較値](releasepair.json)",
        "",
        "|公開元|DB版|旧アプリ／旧DB|新アプリ／旧DB|旧アプリ／新DB|新アプリ／新DB|承認・旧版再送・新版再送|",
        "|---|---|---|---|---|---|---|",
    ]
    for row in data["results"].values():
        cells = "|".join(row["matrix"][name] for name in ("old/old", "new/old", "old/new", "new/new"))
        codes = "・".join(map(str, row["approval"]))
        lines.append(f"|{row['tag']} `{row['commit']}`|{row['old']}→{row['new']}|{cells}|{codes}|")
    lines += [
        "",
        "旧列の廃止は一時DBでの模擬。列追加、移送、全行照合、読取切替と退避検証の間は旧列を保持する。切替直前の旧版更新も再照合する。旧列廃止後は旧版の起動を禁止し、別DBへの復元後に旧列で読み書きできることを確かめる。",
        "",
        "```sh",
        f"RECOVERY_BASE_SHA={data['base']} bash tests/recovery/check.sh",
        "```",
        "",
    ]
    (path / "releasepair.json").write_text(json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n")
    (path / "releasepair.md").write_text("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = collect(args.report, git("rev-parse", "HEAD"))
    args.output.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
