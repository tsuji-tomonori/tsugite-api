"""配備される全Lambdaのログ経路と、長いエラーを含むSNSメールの本文を照合する。"""

import gzip
import json
import tomllib
from io import BytesIO
from unittest.mock import Mock

from aws_cdk import App
from aws_cdk.assertions import Template

from packages.infra.src.components.alerts import ROOT
from packages.infra.src.ops import notify
from packages.infra.src.stack import CatalogStack


def test_lambda_alert_coverage(tmp_path, record_property):
    """CDKの補助関数を含む全LambdaがJSONで記録し、同じ通知経路で購読される。"""
    template = Template.from_stack(CatalogStack(App(outdir=str(tmp_path)), "TsugiteApi")).to_json()
    resources = template["Resources"]

    def items(kind):
        return {k: v["Properties"] for k, v in resources.items() if v["Type"] == kind}

    functions = list(items("AWS::Lambda::Function").values())
    filters = list(items("AWS::Logs::SubscriptionFilter").values())
    (stream,) = items("AWS::KinesisFirehose::DeliveryStream")
    assert functions and filters
    assert all(f["LoggingConfig"]["LogFormat"] == "JSON" for f in functions)
    groups = {f["LoggingConfig"]["LogGroup"]["Ref"] for f in functions}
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
    (doc,) = items("AWS::SSM::Document").values()
    inputs = doc["Content"]["mainSteps"][0]["inputs"]
    assert inputs["InputPayload"]["topic"] == {"Ref": topic}
    assert inputs["Script"] == (ROOT / "packages/infra/src/ops/notify.py").read_text()
    record_property(
        "measurement", f"全{len(functions)}関数、{len(groups)}ロググループの購読とSNS宛先を照合"
    )


def test_alert_batch_email(monkeypatch):
    """複数gzipバッチから制御イベントを除き、長い日本語のエラーを欠落なく転送する。"""
    original = json.dumps({"stackTrace": ["原因\n詳細" * 35000]}, ensure_ascii=False)
    batch = {
        "messageType": "DATA_MESSAGE",
        "logGroup": "/aws/lambda/api",
        "logStream": "2026/12/01/[$LATEST]abc",
        "logEvents": [{"id": "event-1", "message": original}, {"id": "event-2", "message": "error"}],
    }
    data = b"".join(
        gzip.compress(json.dumps(b).encode())
        for b in [
            {"messageType": "CONTROL_MESSAGE"},
            batch,
            batch | {"logEvents": [{"id": "event-3", "message": "third"}]},
        ]
    )
    sns, s3 = Mock(), Mock()
    s3.get_object.return_value = {"Body": BytesIO(data)}
    monkeypatch.setattr(notify.boto3, "client", lambda name, **kwargs: {"sns": sns, "s3": s3}[name])
    monkeypatch.setattr(notify.time, "sleep", lambda _: None)
    notify.notify(
        {"region": "ap-northeast-1", "bucket": "buffer", "key": "batch", "topic": "topic"}, None
    )
    s3.get_object.assert_called_once_with(Bucket="buffer", Key="batch")
    messages = [call.kwargs["Message"] for call in sns.publish.call_args_list]
    assert all(call.kwargs["TopicArn"] == "topic" for call in sns.publish.call_args_list)
    assert all(len(m.encode()) <= 262144 for m in messages)
    assert all(
        "log-group/$252Faws$252Flambda$252Fapi/log-events/2026$252F12$252F01$252F$255B$2524LATEST$255Dabc"
        in m
        for m in messages
    )
    assert "".join(m.split("\n\n", 1)[1] for m in messages if "イベントID event-1\n" in m) == original
    assert messages[-2].endswith("\n\nerror") and messages[-1].endswith("\n\nthird")
