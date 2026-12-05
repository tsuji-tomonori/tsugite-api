"""本番に配備するCloudWatch Logsフィルタに障害と正常応答のイベントを渡す。"""

import gzip
import json
from time import time

from packages.infra.src.components.alerts import ERROR_FILTER
from packages.infra.src.ops.notify import notify
from tests.e2e.aws.failure_logs import failure_logs


def test_lambda_error_filter(aws, record_property):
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
    logs = aws.client("logs")
    result = logs.test_metric_filter(
        filterPattern=ERROR_FILTER, logEventMessages=[json.dumps(e) for e in events]
    )
    observed = [json.loads(match["eventMessage"]) for match in result["matches"]]
    assert observed == [events[i] for i in (3, 4, 7, 8, 9, 10)]
    record_property(
        "measurement", f"TestMetricFilter: {len(events)}件中の障害{len(observed)}件だけが一致"
    )


def test_sns_error_delivery(aws, record_property, monkeypatch, capsys):
    """5種類の障害の実ログをフィルタからSNS購読先まで照合し、識別子と原因を追跡する。"""
    s3, sns, sqs = (aws.client(name) for name in ("s3", "sns", "sqs"))
    bucket = "tsugite-alert-test"
    s3.create_bucket(Bucket=bucket)
    topic = sns.create_topic(Name="LambdaErrorTest")["TopicArn"]
    queue = sqs.create_queue(QueueName="LambdaErrorInbox")["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=queue, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    sqs.set_queue_attributes(
        QueueUrl=queue,
        Attributes={
            "Policy": json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {"Service": "sns.amazonaws.com"},
                            "Action": "sqs:SendMessage",
                            "Resource": arn,
                            "Condition": {"ArnEquals": {"aws:SourceArn": topic}},
                        }
                    ],
                }
            )
        },
    )
    sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=arn)
    logs = aws.client("logs")
    batches = []
    logs.create_log_group(logGroupName="/catalog")
    stamp = int(time() * 1000)
    cases = []
    for scenario, entry in failure_logs(monkeypatch, capsys):
        error = json.dumps(entry, ensure_ascii=False)
        result = logs.test_metric_filter(filterPattern=ERROR_FILTER, logEventMessages=[error])
        assert [m["eventMessage"] for m in result["matches"]] == [error]
        stream = f"{entry['lambda_name']}/{scenario}"
        logs.create_log_stream(logGroupName="/catalog", logStreamName=stream)
        history = {"lambda_request_id": entry["lambda_request_id"], "level": "INFO", "event": scenario}
        logs.put_log_events(
            logGroupName="/catalog",
            logStreamName=stream,
            logEvents=[{"timestamp": stamp, "message": json.dumps(history)}],
        )
        batch = {
            "messageType": "DATA_MESSAGE",
            "logGroup": "/catalog",
            "logStream": stream,
            "logEvents": [{"id": scenario, "timestamp": stamp, "message": error}],
        }
        batches.append(gzip.compress(json.dumps(batch).encode()))
        cases.append((scenario, entry, stream))
    key = "errors/five-failures"
    s3.put_object(Bucket=bucket, Key=key, Body=b"".join(batches))
    event = {"Records": [{"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}]}
    monkeypatch.setenv("AWS_REGION", aws.region_name)
    monkeypatch.setenv("ALERT_TOPIC", topic)
    notify(event, None)
    notify(event, None)
    delivery = sqs.receive_message(QueueUrl=queue, WaitTimeSeconds=5)["Messages"][0]
    envelope = json.loads(delivery["Body"])
    assert envelope["TopicArn"] == topic and envelope["Subject"] == "【継手API】障害ログ 5件"
    message = envelope["Message"]
    assert "private-payload-marker" not in message
    for scenario, entry, stream in cases:
        assert "log-group/$252Fcatalog/log-events/" + stream.replace("/", "$252F") in message
        assert f"イベントID　{scenario}\n" in message
        assert entry["errorType"] in message and entry["trace_id"] in message
        assert f"event　{scenario}\n" in message
    sqs.delete_message(QueueUrl=queue, ReceiptHandle=delivery["ReceiptHandle"])
    assert not sqs.receive_message(QueueUrl=queue, WaitTimeSeconds=1).get("Messages")
    record_property("observation", message)
