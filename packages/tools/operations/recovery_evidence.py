"""隔離演習の操作記録と合成データを突き合わせ、移行後の業務再開を判定する。"""

import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from packages.tools.operations.recovery_drill import REGION

# 演習の合成行だけを採取する。仕様本文、個人情報や鍵を記録しない。
COLUMNS = {
    "assets": ("id", "owner", "revision", "published"),
    "access_rights": ("id", "asset_id", "project", "environment", "status", "revision"),
    "audit_events": ("id", "at", "action", "asset_id", "request_id"),
    "alert_rules": ("id", "asset_id", "enabled", "calls"),
    "spec_releases": ("asset_id", "number", "digest"),
}
GOALS = {"logical-restore": (86400, 28800), "release-rollback": (0, 3600)}


def instant(value: str) -> datetime:
    """時差が不明な記録を拒否し、同一時点をUTCで比較する。"""
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError("時差のない記録")
    return moment.astimezone(UTC)


def inventory(snapshot: dict, migrated: bool) -> dict:
    """合成行の主キー、保存列、時系列と代表クエリの結果を確認する。"""
    tables = snapshot["tables"]
    counts = {}
    for name, columns in COLUMNS.items():
        if migrated and name == "alert_rules":
            columns = (*columns, "observation_generation")
        rows = tables[name]
        ids = [row.get("id", (row.get("asset_id"), row.get("number"))) for row in rows]
        if not rows or len(set(ids)) != len(ids) or any(set(row) != set(columns) for row in rows):
            raise ValueError(f"キーまたは保存列の不一致 {name}")
        counts[name] = len(rows)
    audit = [(instant(row["at"]), row["id"]) for row in tables["audit_events"]]
    if audit != sorted(audit) or audit[-1][0] > instant(snapshot["committed"]):
        raise ValueError("監査順序または最終確定時刻")
    expected = {
        "published": sorted(row["id"] for row in tables["assets"] if row["published"]),
        "approved": sorted(row["id"] for row in tables["access_rights"] if row["status"] == "approved"),
        "specs": sorted(row["digest"] for row in tables["spec_releases"]),
    }
    if not all(expected.values()) or snapshot["queries"] != expected or not snapshot["s3_version"]:
        raise ValueError("公開検索・承認済み権限またはS3仕様の照合")
    return counts


def baseline(record: dict, logical: bool) -> tuple[dict, dict]:
    """移行を通した行を照合し、復旧点以降の差分を行キーごとに算出する。"""
    before, point, last = (record[key] for key in ("before", "point", "last"))
    counts = {key: inventory(record[key], key != "before") for key in ("before", "point", "last")}
    if not (int(before["schema"]) < int(point["schema"]) == int(last["schema"])) or not (
        int(before["app"]) < int(point["app"]) == int(last["app"])
    ):
        raise ValueError("移行前後の版")
    for name, fields in COLUMNS.items():
        projected = [{key: row[key] for key in fields} for row in point["tables"][name]]
        if projected != before["tables"][name]:
            raise ValueError(f"移行時に値が変化 {name}")
    if before["s3_version"] != point["s3_version"]:
        raise ValueError("移行時の仕様版")
    expected = point if logical else last
    delta = {}
    for name in COLUMNS:

        def keyed(snapshot: dict) -> dict:
            return {
                row["id"] if "id" in row else f"{row['asset_id']}/{row['number']}": row
                for row in snapshot["tables"][name]
            }

        kept, recent = keyed(expected), keyed(last)
        changed = sorted(key for key in kept.keys() | recent.keys() if kept.get(key) != recent.get(key))
        if changed:
            delta[name] = changed
    if record["lost"] != delta or (delta and not record["explanation"].strip()):
        raise ValueError("復旧点以降に失う更新の説明")
    return expected, counts


def verify(action: dict, record: dict) -> dict:
    """手動操作と同じ実行・接続先に限り、復旧点から撤収までの証跡を照合する。"""
    scenario = action["scenario"]
    logical = scenario == "logical-restore"
    result = action["result"]
    account = action["account"]
    if not re.fullmatch(r"[0-9]{12}", account) or not re.fullmatch(
        rf"arn:aws:dsql:{REGION}:{account}:cluster/[A-Za-z0-9-]+", action["source"]
    ):
        raise ValueError("演習アカウント")
    if not record.get("resumed") or record.get("synthetic") is not True:
        raise ValueError("合成データによる業務再開の観測が必要")
    if any(action[key] != record[key] for key in ("sha", "run", "source", "scenario")):
        raise ValueError("操作記録と観測元の不一致")
    expected, counts = baseline(record, logical)
    if logical:
        if (
            not result["job"]
            or result["point"] != record["target"]
            or result["cluster"] == action["source"]
            or not re.fullmatch(
                rf"arn:aws:dsql:{REGION}:{account}:cluster/[A-Za-z0-9-]+", result["cluster"]
            )
            or not instant(expected["committed"])
            <= instant(result["point_at"])
            <= instant(record["last"]["committed"])
        ):
            raise ValueError("復元先または復旧点")
        cluster, app = result["cluster"], expected["app"]
    else:
        if (
            result["alias"] != record["target"]
            or result["version"] != record["before"]["app"]
            or result["previous"] != record["last"]["app"]
        ):
            raise ValueError("切り戻し対象版")
        cluster, app = action["source"], result["version"]
    if record["connected"] != cluster:
        raise ValueError("接続先の取り違え")
    observed = record["restored"]
    if observed["schema"] != expected["schema"] or observed["app"] != app:
        raise ValueError("復旧後のスキーマまたはアプリ版")
    for name in COLUMNS:
        if observed["tables"][name] != expected["tables"][name]:
            raise ValueError(f"復旧後の確定行 {name}")
    if (
        observed["committed"] != expected["committed"]
        or observed["queries"] != expected["queries"]
        or observed["s3_version"] != expected["s3_version"]
    ):
        raise ValueError("復旧後の検索または仕様版")
    counts["restored"] = inventory(observed, True)
    if record["probes"] != {
        "login": 200,
        "search": 200,
        "other_project": 403,
        "apply": 201,
        "approve": 200,
        "invoke": 200,
        "revoke": 200,
        "after_revoke": 403,
    }:
        raise ValueError("業務操作または権限の不一致")
    write = record["write"]
    if (
        not write["key"]
        or write["status"] != "revoked"
        or write["revision"] != 3
        or write["audit"] != ["apply", "approve", "revoke"]
        or write["key"] in {row["id"] for row in expected["tables"]["access_rights"]}
    ):
        raise ValueError("再開後の確定書込みまたは監査")
    cost = record["cost_yen"]
    if (
        record["remaining_resources"] != []
        or record["access_restored"] is not True
        or not isinstance(cost, (int, float))
        or isinstance(cost, bool)
        or not 0 <= cost <= action["remaining_yen"]
    ):
        raise ValueError("撤収または費用")
    failure, resumed = instant(record["failure"]), instant(record["resumed"])
    if not (
        instant(record["before"]["committed"])
        <= instant(record["point"]["committed"])
        <= instant(record["last"]["committed"])
        <= failure
        <= instant(action["finished"])
        <= resumed
        <= instant(record["cleanup"])
    ):
        raise ValueError("演習時刻の前後関係")
    rpo = (failure - instant(expected["committed"])).total_seconds()
    rto = (resumed - failure).total_seconds()
    max_loss, max_outage = GOALS[scenario]
    return {
        "scenario": scenario,
        "run": action["run"],
        "sha": action["sha"],
        "counts": counts,
        "lost": record["lost"],
        "rpo_seconds": rpo,
        "rto_seconds": rto,
        "cost_yen": cost,
        "within_goal": rpo <= max_loss and rto <= max_outage,
    }


def report(paths: list[str]) -> dict:
    """模擬記録と手動実測を区別する。操作記録だけなら未測定とする。"""
    if len(paths) < 2:
        return {"status": "未測定"}
    action, record = (json.loads(Path(path).read_text()) for path in paths)
    values = verify(action, record)
    simulated = action.get("example") or record.get("example")
    return {"status": "模擬検査（実測は未測定）" if simulated else "手動演習の記録を照合", **values}


if __name__ == "__main__":
    print(json.dumps(report(sys.argv[1:]), ensure_ascii=False, indent=2))
