"""本番に配備するCloudWatch Logsフィルタに障害と正常応答のイベントを渡す。"""

import json

import boto3

from packages.infra.src.components.alerts import ERROR_FILTER


def test_lambda_error_filter(record_property):
    """HTTP境界値とLambdaの実行ログから、5xx・例外・タイムアウトだけを抽出する。"""
    events = [
        {"status": 200},
        {"status": 403},
        {"status": 499, "level": "ERROR"},
        {"status": 500},
        {"status": 599},
        {"status": 600},
        {"type": "platform.report", "record": {"status": "success"}},
        {"type": "platform.report", "record": {"status": "timeout"}},
        {"type": "platform.initReport", "record": {"status": "error"}},
        {"level": "ERROR", "status": None},
        {"errorType": "RuntimeError"},
        {"level": "INFO"},
    ]
    logs = boto3.client("logs")
    result = logs.test_metric_filter(
        filterPattern=ERROR_FILTER, logEventMessages=[json.dumps(e) for e in events]
    )
    observed = [json.loads(match["eventMessage"]) for match in result["matches"]]
    assert observed == [events[i] for i in (3, 4, 7, 8, 9, 10)]
    record_property(
        "measurement", f"TestMetricFilter: {len(events)}件中の障害{len(observed)}件だけが一致"
    )
