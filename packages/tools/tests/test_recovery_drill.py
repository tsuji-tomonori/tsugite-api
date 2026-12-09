"""手動演習の費用・隔離条件とAWS操作を固定データで検査する。"""

from unittest.mock import Mock

import pytest
import yaml

from packages.tools.operations import recovery_drill as drill

ACCOUNT = "111111111111"
ROLE = f"arn:aws:iam::{ACCOUNT}:role/drill"
FUNCTION = f"arn:aws:lambda:{drill.REGION}:{ACCOUNT}:function:exercise"
CLUSTER = f"arn:aws:dsql:{drill.REGION}:{ACCOUNT}:cluster/fixture"
VARS = {
    "DRILL_SCENARIO": "preflight",
    "DRILL_ACCOUNT": ACCOUNT,
    "PRODUCTION_ACCOUNT": "222222222222",
    "DRILL_ROLE": ROLE,
    "DRILL_ALIAS": FUNCTION + ":recovery-drill",
    "DRILL_VAULT": "exercise",
    "DRILL_SOURCE_CLUSTER": CLUSTER,
    "DRILL_RESTORE_ROLE": f"arn:aws:iam::{ACCOUNT}:role/drill-backup",
    "DRILL_REMAINING_YEN": "25",
    "DRILL_ESTIMATE_YEN": "20",
    "DRILL_RESERVE_YEN": "5",
    "GITHUB_RUN_ID": "123",
}


@pytest.mark.parametrize(
    "changes",
    (
        pytest.param(
            {"PRODUCTION_ACCOUNT": ACCOUNT},
            id="same-account",
            marks=pytest.mark.case_detail("本番と演習が同じアカウントなら拒否する。"),
        ),
        pytest.param(
            {"DRILL_REMAINING_YEN": "24"},
            id="over-budget",
            marks=pytest.mark.case_detail("予備費込みの見積もりが残予算を超えたら拒否する。"),
        ),
        pytest.param(
            {"DRILL_SCENARIO": "release-rollback", "DRILL_TARGET": "2"},
            id="unconfirmed",
            marks=pytest.mark.case_detail("承認されていない切り戻しを拒否する。"),
        ),
        pytest.param(
            {
                "DRILL_SCENARIO": "release-rollback",
                "DRILL_CONFIRMED": "true",
                "DRILL_TARGET": "2",
                "DRILL_ALIAS": FUNCTION + ":live",
            },
            id="non-drill-alias",
            marks=pytest.mark.case_detail("演習用以外のエイリアスを拒否する。"),
        ),
    ),
)
def test_recovery_drill_rejects_invalid_input_without_aws(changes, monkeypatch):
    """無効な演習入力をAWS接続前に拒否する。"""
    aws = Mock()
    monkeypatch.setattr(drill, "aws", aws)
    with pytest.raises(ValueError, match="別アカウント|残予算|承認|エイリアス"):
        drill.run({**VARS, **changes})
    aws.assert_not_called()


def test_recovery_drill_preflight_and_wrong_account(monkeypatch):
    """事前確認はAWSの認証先だけを照合し、別アカウントで停止する。"""
    aws = Mock(return_value={"Account": ACCOUNT})
    monkeypatch.setattr(drill, "aws", aws)
    monkeypatch.setattr(drill, "note", Mock())
    drill.run(VARS)
    aws.assert_called_once_with("sts", "get-caller-identity")
    aws.reset_mock(return_value=True)
    aws.return_value = {"Account": VARS["PRODUCTION_ACCOUNT"]}
    with pytest.raises(ValueError, match="認証先"):
        drill.run(VARS)
    aws.assert_called_once_with("sts", "get-caller-identity")


def test_recovery_drill_rolls_back_only_the_compared_alias(monkeypatch):
    """隔離先で確認したエイリアスの更新番号を指定し、更新後の版を読み戻す。"""
    alias = VARS["DRILL_ALIAS"]
    aws = Mock(
        side_effect=[
            {"Account": ACCOUNT},
            {"AliasArn": alias, "FunctionVersion": "8", "RevisionId": "fixture"},
            {"FunctionArn": FUNCTION + ":7", "Version": "7", "State": "Active"},
            {},
            {"FunctionVersion": "7"},
        ]
    )
    monkeypatch.setattr(drill, "aws", aws)
    monkeypatch.setattr(drill, "note", Mock())
    drill.run(
        {**VARS, "DRILL_SCENARIO": "release-rollback", "DRILL_TARGET": "7", "DRILL_CONFIRMED": "true"}
    )
    assert aws.call_args_list[3].args == (
        "lambda",
        "update-alias",
        "--function-name",
        FUNCTION,
        "--name",
        "recovery-drill",
        "--function-version",
        "7",
        "--revision-id",
        "fixture",
    )
    assert aws.call_args_list[4].args[:2] == ("lambda", "get-alias")


def test_recovery_drill_restores_only_the_allowed_fixture(monkeypatch):
    """許可済み復旧点の出所を確認し、同じ実行を再試行しても一度だけ新規復元を要求する。"""
    log = Mock()
    aws = Mock(
        side_effect=[
            {"Account": ACCOUNT},
            {"Status": "COMPLETED", "ResourceArn": CLUSTER, "CreationDate": "2026-12-08T00:00Z"},
            {"RestoreJobId": "drill-job"},
            {
                "Status": "COMPLETED",
                "CreatedResourceArn": CLUSTER.replace("fixture", "restored"),
                "CompletionDate": "2026-12-08T00:10Z",
            },
        ]
    )
    monkeypatch.setattr(drill, "aws", aws)
    monkeypatch.setattr(drill, "note", log)
    env = {
        **VARS,
        "DRILL_SCENARIO": "logical-restore",
        "DRILL_CONFIRMED": "true",
        "DRILL_TARGET": CLUSTER + "/backup/known-point",
    }
    drill.run(env)
    assert aws.call_args_list[2].args[-2:] == ("--idempotency-token", "tsugite-recovery-123")
    assert aws.call_args_list[3].args[-1] == "drill-job"
    assert "drill-job" in str(log.call_args_list)
    aws.reset_mock()
    aws.side_effect = [
        {"Account": ACCOUNT},
        {"Status": "COMPLETED", "ResourceArn": CLUSTER.replace("fixture", "unrelated")},
    ]
    with pytest.raises(ValueError, match="利用可能な復旧点"):
        drill.run(env)
    assert aws.call_count == 2


def test_recovery_drill_workflow_only_runs_manually():
    """手動起動の既定値とOIDC前の入力検査を照合する。"""
    root = drill.BUDGET.parents[2]
    workflow = yaml.load(
        (root / ".github/workflows/recovery-drill.yml").read_text(), Loader=yaml.BaseLoader
    )
    assert set(workflow["on"]) == {"workflow_dispatch"}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert inputs["scenario"]["default"] == "preflight"
    assert inputs["confirmed"]["default"] == "false"
    job = workflow["jobs"]["rehearse"]
    assert job["environment"] == "recovery-drill"
    assert "github.ref == 'refs/heads/main'" in job["if"]
    steps = job["steps"]
    assert steps[1]["run"].endswith("recovery_drill check")
    assert steps[2]["uses"].startswith("aws-actions/configure-aws-credentials@")
    assert steps[3]["run"].endswith("recovery_drill run")


def test_recovery_drill_rejects_untrusted_inputs_and_rollbacks(monkeypatch):
    """演習の対象・復旧点・残予算・ロールの誤りと切替の未反映を識別する。"""
    base = {
        **VARS,
        "DRILL_SCENARIO": "logical-restore",
        "DRILL_CONFIRMED": "true",
        "DRILL_TARGET": CLUSTER + "/backup/fixture",
    }
    aws = Mock()
    monkeypatch.setattr(drill, "aws", aws)
    for field, value, reason in (
        ("DRILL_ACCOUNT", "", "アカウントID"),
        ("DRILL_ROLE", "", "OIDC"),
        ("DRILL_ESTIMATE_YEN", "-1", "整数"),
        ("DRILL_SCENARIO", "other", "種類"),
        ("DRILL_SOURCE_CLUSTER", FUNCTION, "クラスター"),
        ("DRILL_TARGET", "bad", "復旧点"),
        ("DRILL_RESTORE_ROLE", ROLE, "サービスロール"),
        ("DRILL_SCENARIO", "release-rollback", "版番号"),
    ):
        with pytest.raises(ValueError, match=reason):
            drill.run({**base, field: value})
        aws.assert_not_called()

    alias = VARS["DRILL_ALIAS"]
    current = {"AliasArn": alias, "FunctionVersion": "8", "RevisionId": "revision"}
    good = {"FunctionArn": FUNCTION + ":7", "Version": "7", "State": "Active"}
    for responses, reason, count in (
        ([{**current, "RoutingConfig": {"AdditionalVersionWeights": {"9": 0.5}}}], "重み付き", 1),
        ([{**current, "FunctionVersion": "7"}], "すでに正常版", 1),
        ([current, {**good, "State": "Pending"}], "有効な公開版", 2),
        ([current, good, {}, {"FunctionVersion": "8"}], "切り戻し後", 4),
    ):
        aws.reset_mock()
        aws.side_effect = responses
        with pytest.raises(ValueError, match=reason):
            drill.rollback(alias, "7")
        assert aws.call_count == count


def test_restore_distinguishes_failure_timeout_and_original_cluster(monkeypatch):
    """復元中は同じジョブを監視し、失敗・時間切れ・元クラスター上書きを完了扱いしない。"""
    start = [
        {"Status": "COMPLETED", "ResourceArn": CLUSTER, "CreationDate": "時刻"},
        {"RestoreJobId": "job"},
    ]
    env = {**VARS, "DRILL_TARGET": CLUSTER + "/backup/fixture"}
    monkeypatch.setattr(drill, "sleep", Mock())
    monkeypatch.setattr(drill, "note", Mock())
    for statuses, times, reason in (
        ([{"Status": "FAILED"}], [0, 1], "終了しました"),
        ([{"Status": "RUNNING"}], [0, 1, 5000], "待機時間"),
        ([{"Status": "COMPLETED", "CreatedResourceArn": CLUSTER}], [0, 1], "新規クラスター"),
    ):
        aws = Mock(side_effect=[*start, *statuses])
        monkeypatch.setattr(drill, "aws", aws)
        monkeypatch.setattr(drill, "monotonic", Mock(side_effect=times))
        with pytest.raises(ValueError, match=reason):
            drill.restore(env)
        assert [call.args[:2] for call in aws.call_args_list] == [
            ("backup", "describe-recovery-point"),
            ("backup", "start-restore-job"),
            ("backup", "describe-restore-job"),
        ]
