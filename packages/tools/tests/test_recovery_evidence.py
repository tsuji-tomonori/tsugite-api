"""合成データで切り戻しと時点復元の判定を検査する。"""

import json
from unittest.mock import Mock

import pytest

from packages.tools.operations import recovery_drill as drill
from packages.tools.operations import recovery_evidence as evidence
from packages.tools.tests.test_recovery_drill import VARS

ROOT = drill.BUDGET.parents[2]
PATHS = [str(ROOT / f"docs/examples/recovery-{name}.json") for name in ("action", "record")]


def example():
    return (
        json.loads((ROOT / "docs/examples/recovery-action.json").read_text()),
        json.loads((ROOT / "docs/examples/recovery-record.json").read_text()),
    )


def rollback():
    action, record = example()
    action["scenario"] = record["scenario"] = "release-rollback"
    record["target"] = VARS["DRILL_ALIAS"]
    record["connected"] = record["source"]
    record["lost"] = {}
    record["restored"] = {**record["last"], "app": "7"}
    action["result"] = {"alias": record["target"], "previous": "8", "version": "7"}
    return action, record


def test_drill_comparison():
    """時点復元の損失、旧版切り戻しの損失なしと実測未実施の区別を確認する。"""
    assert evidence.report([]) == evidence.report(PATHS[:1]) == {"status": "未測定"}
    actual = evidence.report(PATHS)
    assert actual["status"] == "模擬検査（実測は未測定）"
    assert actual["within_goal"] and actual["rpo_seconds"] == 600 and actual["rto_seconds"] == 1200
    assert actual["lost"] == {"audit_events": ["2"], "alert_rules": ["rule"]}
    assert actual["counts"]["restored"]["audit_events"] == 2
    action, record = rollback()
    record.update(resumed="2026-12-08T01:20Z", cleanup="2026-12-08T01:21Z")
    result = evidence.verify(action, record)
    assert result["within_goal"] and result["rpo_seconds"] == 0 and result["rto_seconds"] == 3600
    record["resumed"] = "2026-12-08T01:20:01Z"
    assert not evidence.verify(action, record)["within_goal"]
    action["result"]["version"] = "2"
    with pytest.raises(ValueError, match="対象版"):
        evidence.verify(action, record)


def test_drill_observation_defects():
    """復旧操作の成功後でも対象違い、監査欠落、旧版DB、書込み失敗や時刻の矛盾を拒否する。"""
    for path, value, reason in (
        ("resumed", None, "業務再開"),
        ("connected", VARS["DRILL_SOURCE_CLUSTER"], "接続先"),
        ("restored.schema", "028", "スキーマ"),
        ("restored.tables.audit_events", [], "確定行 audit_events"),
        ("write.status", "approved", "確定書込み"),
        ("probes.after_revoke", 200, "権限"),
        ("lost", {}, "失う更新"),
        ("sha", "b" * 40, "観測元"),
        ("before.schema", "029", "移行前後"),
        ("target", "different", "復旧点"),
        ("point.tables.assets", [], "保存列"),
        ("point.tables.audit_events.0.at", "2026-12-08T00:02Z", "監査順序"),
        ("before.tables.assets.0.owner", "different", "移行時に値"),
        ("before.s3_version", "stale", "移行時の仕様版"),
        ("point.queries.published", [], "公開検索"),
        ("restored.s3_version", "different", "復旧後の検索"),
        ("cost_yen", 26, "費用"),
        ("remaining_resources", ["cluster"], "撤収"),
        ("resumed", "2026-12-08T00:10Z", "前後関係"),
        ("resumed", "2026-12-08T00:40", "時差"),
    ):
        action, record = example()
        *steps, key = path.split(".")
        node = record
        for name in steps:
            node = node[int(name)] if name.isdigit() else node[name]
        node[key] = value
        try:
            evidence.verify(action, record)
        except ValueError as exc:
            assert reason in str(exc), (path, exc)
        else:
            assert False, f"[recovery-observation] {path}"
    action["account"] = "222222222222"
    with pytest.raises(ValueError, match="アカウント"):
        evidence.verify(action, record)


def test_drill_receipt(tmp_path, monkeypatch):
    """模擬した手動実行のSHA・復旧点・新規クラスターと版番号を同じ業務観測に結ぶ。"""
    path = tmp_path / "receipt.json"
    monkeypatch.setattr(drill, "note", Mock())
    for action, record in (example(), rollback()):
        result = action["result"]
        if "job" in result:
            responses = [
                {
                    "Status": "COMPLETED",
                    "ResourceArn": action["source"],
                    "CreationDate": result["point_at"],
                },
                {"RestoreJobId": result["job"]},
                {
                    "Status": "COMPLETED",
                    "CreatedResourceArn": result["cluster"],
                    "CompletionDate": action["finished"],
                },
            ]
        else:
            responses = [
                {"AliasArn": result["alias"], "FunctionVersion": "8", "RevisionId": "fixture"},
                {"FunctionArn": result["alias"].rsplit(":", 1)[0], "Version": "7", "State": "Active"},
                {},
                {"FunctionVersion": "7"},
            ]
        monkeypatch.setattr(drill, "aws", Mock(side_effect=[{"Account": action["account"]}, *responses]))
        drill.run(
            {
                **VARS,
                "DRILL_SCENARIO": action["scenario"],
                "DRILL_TARGET": result.get("point", "7"),
                "DRILL_CONFIRMED": "true",
                "GITHUB_SHA": action["sha"],
                "DRILL_RECEIPT": str(path),
            }
        )
        receipt = json.loads(path.read_text())
        assert receipt["status"] == "業務再開は未測定"
        assert {**receipt, "example": True, "finished": action["finished"]} == action
        assert evidence.verify(action, record)["within_goal"]
