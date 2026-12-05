"""配備される全Lambdaのログ経路と、長いエラーを含むSNSメールの本文を照合する。"""

import gzip
import json
import tomllib
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import Mock

import pytest
from aws_cdk import App
from aws_cdk.assertions import Template
from botocore.exceptions import ClientError

from packages.infra.src.components.alerts import ROOT
from packages.infra.src.ops import notify
from packages.infra.src.stack import CatalogStack


def test_lambda_alert_coverage(tmp_path, record_property):
    """業務ログの購読からS3・通知関数・SNSまでの接続と通知関数の独立監視を照合する。"""
    template = Template.from_stack(CatalogStack(App(outdir=str(tmp_path)), "TsugiteApi")).to_json()
    resources = template["Resources"]

    def items(kind):
        return {k: v["Properties"] for k, v in resources.items() if v["Type"] == kind}

    functions = list(items("AWS::Lambda::Function").values())
    filters = list(items("AWS::Logs::SubscriptionFilter").values())
    (stream,) = items("AWS::KinesisFirehose::DeliveryStream")
    assert functions and filters
    assert all(f["LoggingConfig"]["LogFormat"] == "JSON" for f in functions)
    (mail,) = [f for f in functions if f["Handler"] == "notify.notify"]
    groups = {f["LoggingConfig"]["LogGroup"]["Ref"] for f in functions if f != mail}
    assert mail["LoggingConfig"]["LogGroup"]["Ref"] not in groups
    assert len(filters) == len(groups) == 1
    assert {f["LogGroupName"]["Ref"] for f in filters} == groups
    for f in filters:
        assert f["DestinationArn"] == {"Fn::GetAtt": [stream, "Arn"]}
        assert "$.status >= 500 && $.status < 600" in f["FilterPattern"]
        assert '$.record.status = "timeout"' in f["FilterPattern"]
    (topic,) = items("AWS::SNS::Topic")
    (subscription,) = items("AWS::SNS::Subscription").values()
    assert subscription["Protocol"] == "email" and subscription["TopicArn"] == {"Ref": topic}
    config = tomllib.loads((ROOT / "deploy/config/alerts.toml").read_text())
    assert template["Parameters"][subscription["Endpoint"]["Ref"]]["Default"] == config["email"]
    assert mail["Environment"]["Variables"]["ALERT_TOPIC"] == {"Ref": topic}
    role = mail["Role"]["Fn::GetAtt"][0]
    assert any(
        "logs:FilterLogEvents" in [statement["Action"]]
        and statement["Resource"] == {"Fn::GetAtt": [next(iter(groups)), "Arn"]}
        for policy in items("AWS::IAM::Policy").values()
        if {"Ref": role} in policy["Roles"]
        for statement in policy["PolicyDocument"]["Statement"]
    )
    assert "ReservedConcurrentExecutions" not in mail
    (notification,) = items("Custom::S3BucketNotifications").values()
    (target,) = notification["NotificationConfiguration"]["LambdaFunctionConfigurations"]
    assert target["Events"] == ["s3:ObjectCreated:*"]
    assert target["Filter"]["Key"]["FilterRules"] == [{"Name": "prefix", "Value": "errors/"}]
    function_id = target["LambdaFunctionArn"]["Fn::GetAtt"][0]
    assert items("AWS::Lambda::Function")[function_id] == mail
    assert any(
        p["Principal"] == "s3.amazonaws.com"
        and p["Action"] == "lambda:InvokeFunction"
        and p.get("SourceArn")
        and p["FunctionName"] == target["LambdaFunctionArn"]
        for p in items("AWS::Lambda::Permission").values()
    )
    assert any(a["MetricName"] == "Errors" for a in items("AWS::CloudWatch::Alarm").values())
    record_property("measurement", f"業務ログを集約し、S3から{function_id}とSNSへの通知を照合")


def test_alert_batch_email(monkeypatch):
    """複数ストリームを日本語の1通にまとめ、サイズ超過、重複配送、送信失敗を区別する。"""

    def member(stream, events):
        batch = {
            "messageType": "DATA_MESSAGE",
            "logGroup": "/aws/lambda/api",
            "logStream": stream,
            "logEvents": [
                {"id": str(i), "timestamp": 1796451600000, "message": msg} for i, msg in events
            ],
        }
        return gzip.compress(json.dumps(batch).encode())

    control = gzip.compress(b'{"messageType":"CONTROL_MESSAGE"}')
    data = control + member(
        "first", [(1, '{"status":502,"errorType":"HTTPStatusError","token":"secret"}')]
    )
    data += member("second", [(2, "日本語のエラー"), (3, "長" * 100000)])
    assert notify.notify({"Event": "s3:TestEvent"}, None) is None
    sns, s3 = Mock(), Mock()
    clients = {"sns": sns, "s3": s3, "logs": Mock()}
    monkeypatch.setattr(notify.boto3, "client", lambda name, **kwargs: clients[name])
    monkeypatch.setenv("AWS_REGION", "ap-northeast-1")
    monkeypatch.setenv("ALERT_TOPIC", "topic")
    event = {"Records": [{"s3": {"bucket": {"name": "buffer"}, "object": {"key": "errors/a+b"}}}]}
    s3.put_object.return_value = {"ETag": "mine"}
    s3.get_object_tagging.return_value = {"TagSet": []}
    s3.get_object.side_effect = lambda **kwargs: {"Body": BytesIO(data)}
    sns.publish.side_effect = RuntimeError("SNS")
    with pytest.raises(RuntimeError, match="SNS"):
        notify.notify(event, None)
    s3.put_object_tagging.assert_not_called()
    sns.publish.reset_mock(side_effect=True)
    notify.notify(event, None)
    s3.get_object.assert_called_with(Bucket="buffer", Key="errors/a b")
    sent = [call.kwargs for call in sns.publish.call_args_list]
    assert len(sent) > 1
    for index, part in enumerate(sent, 1):
        assert part["Subject"].startswith("【継手API】障害ログ 3件 [")
        assert part["Subject"].endswith(f" {index}/{len(sent)}]") and part["TopicArn"] == "topic"
        assert len(part["Message"].encode()) <= notify.SNS_BYTES
    message = "".join(part["Message"] for part in sent)
    assert "HTTPステータス　502" in message and "例外　HTTPStatusError" in message
    assert "長" * 100000 in message and "日本語のエラー" in message
    assert "secret" not in message and "JST" in message
    assert "log-events/first" in message and "log-events/second" in message
    assert "prefix=errors%2Fa%20b" in message
    s3.get_object_tagging.return_value = {"TagSet": [{"Key": "notified", "Value": "true"}]}
    notify.notify(event, None)
    assert sns.publish.call_count == len(sent)
    assert notify.batch_mail(control, "region", "bucket", "key") is None
    with pytest.raises(gzip.BadGzipFile):
        notify.batch_mail(data[:-1], "region", "bucket", "key")

    target = {"Bucket": "buffer", "Key": "errors/one"}
    occupied = ClientError(
        {"Error": {"Code": "PreconditionFailed"}, "ResponseMetadata": {"HTTPStatusCode": 412}},
        "PutObject",
    )
    s3.put_object.side_effect = occupied
    current = {"ETag": "old", "LastModified": datetime.now(UTC), "Metadata": {}}
    s3.head_object.return_value = current
    with pytest.raises(RuntimeError, match="処理中"):
        notify.claim_file(s3, target)
    for state in (
        {"Metadata": {"retry": "yes"}},
        {"LastModified": datetime.now(UTC) - timedelta(minutes=3)},
    ):
        s3.head_object.return_value = current | state
        s3.put_object.side_effect = [occupied, {"ETag": "new"}]
        marker, etag, resume = notify.claim_file(s3, target)
        assert marker == {"Bucket": "buffer", "Key": "mail-locks/errors/one"} and etag == "new"
        assert resume is None
        assert s3.put_object.call_args.kwargs["IfMatch"] == "old"


def test_alert_contains_invocation_history():
    """同一セッションの別要求を混ぜず、空ページの後の関連ログと上流の応答を本文で確認できる。"""
    rid = "00000000-0000-4000-8000-000000000001"
    error = {
        "lambda_request_id": rid,
        "status": 502,
        "upstream_http": {"method": "HEAD", "status": "307", "location": "https://sample.test/sandbox/"},
    }
    stamp = 1796467600000
    batch = {
        "messageType": "DATA_MESSAGE",
        "logGroup": "unified",
        "logStream": "stream",
        "logEvents": [{"id": "failure", "timestamp": stamp, "message": json.dumps(error)}],
    }
    client = Mock()
    pages = client.get_paginator.return_value.paginate
    pages.return_value = [
        {"events": []},
        {
            "events": [
                {"eventId": key, "timestamp": stamp, "message": json.dumps(record)}
                for key, record in [
                    ("start", {"record": {"requestId": rid}, "type": "platform.start"}),
                    ("info", {"lambda_request_id": rid, "level": "INFO", "token": "private"}),
                    ("other", {"lambda_request_id": "other", "message": "foreign"}),
                    ("failure", error),
                ]
            ]
        },
    ]
    subject, message = notify.batch_mail(
        gzip.compress(json.dumps(batch).encode()), "r", "b", "k", client
    )
    assert subject == "【継手API】障害ログ 1件"
    assert message.count("イベントID　failure") == 1 and "HTTPステータス　307" in message
    assert "転送先　https://sample.test/sandbox/" in message and "HTTPステータス　502" in message
    assert "platform.start" in message and "level　INFO" in message
    assert "private" not in message and "foreign" not in message
    client.get_paginator.assert_called_once_with("filter_log_events")
    query = pages.call_args.kwargs
    assert query["logGroupName"] == "unified" and query["logStreamNames"] == ["stream"]
    assert all(
        f'{field} = "{rid}"' in query["filterPattern"]
        for field in ("$.lambda_request_id", "$.requestId", "$.record.requestId")
    )


def test_resume_split_alert(monkeypatch):
    """2通目の一時失敗後は確定済みの本文と連番を使い、未送信部分だけを再送する。"""
    parts = [("障害 1/3", "一"), ("障害 2/3", "二"), ("障害 3/3", "三")]
    target = {"Bucket": "bucket", "Key": "errors/file"}
    event = {"Records": [{"s3": {"bucket": {"name": "bucket"}, "object": {"key": "errors/file"}}}]}
    s3, sns = Mock(), Mock()
    clients = {"sns": sns, "s3": s3, "logs": Mock()}
    monkeypatch.setattr(notify.boto3, "client", lambda name, **kwargs: clients[name])
    monkeypatch.setenv("AWS_REGION", "region")
    monkeypatch.setenv("ALERT_TOPIC", "topic")
    s3.get_object_tagging.return_value = {"TagSet": []}
    s3.put_object.return_value = {"ETag": "tag"}
    marker = {"Bucket": "bucket", "Key": "mail-locks/errors/file"}
    monkeypatch.setattr(
        notify, "claim_file", Mock(side_effect=[(marker, "tag", None), (marker, "tag", 1)])
    )
    s3.get_object.side_effect = [
        {"Body": BytesIO(b"source")},
        {"Body": BytesIO(gzip.compress(json.dumps(parts).encode()))},
    ]
    monkeypatch.setattr(notify, "batch_mail", Mock(return_value=("subject", "body")))
    monkeypatch.setattr(notify, "mail_parts", Mock(return_value=parts))
    sns.publish.side_effect = [None, RuntimeError("SNS"), None, None]
    with pytest.raises(RuntimeError, match="SNS"):
        notify.notify(event, None)
    assert s3.put_object.call_args.kwargs["Metadata"] == {"next": "1", "retry": "yes"}
    s3.put_object_tagging.assert_not_called()
    notify.notify(event, None)
    assert [c.kwargs["Message"] for c in sns.publish.call_args_list] == ["一", "二", "二", "三"]
    s3.get_object.assert_called_with(Bucket=target["Bucket"], Key=marker["Key"] + "/parts.json.gz")
    s3.put_object_tagging.assert_called_once()
