"""CloudWatch Logsの障害イベントをストリームへのリンクとともにSNSで転送する。"""

import json
import time
import zlib
from urllib.parse import quote

import boto3

SNS_BYTES = 256 * 1024


def envelopes(data):
    while data:
        member = zlib.decompressobj(16 + zlib.MAX_WBITS)
        payload = member.decompress(data)
        if not member.eof:
            raise ValueError("ログのgzipデータが途中で終了しました")
        batch = json.loads(payload)
        if batch["messageType"] == "DATA_MESSAGE":
            yield batch
        data = member.unused_data


def stream_url(region, group, stream):
    def fragment(value):
        return quote(quote(value, safe=""), safe="").replace("%", "$")

    return (
        f"https://{region}.console.aws.amazon.com/cloudwatch/home?region={region}"
        f"#logsV2:log-groups/log-group/{fragment(group)}/log-events/{fragment(stream)}"
    )


def messages(region, batch):
    url = stream_url(region, batch["logGroup"], batch["logStream"])
    for event in batch["logEvents"]:
        header = f"{url}\nイベントID {event['id']}\n"
        payload = event["message"].encode("utf-8")
        limit = SNS_BYTES - len(header.encode("utf-8")) - 64
        offset = 0
        while offset < len(payload):
            end = min(offset + limit, len(payload))
            while end < len(payload) and payload[end] & 0xC0 == 0x80:
                end -= 1
            text = payload[offset:end].decode("utf-8")
            yield f"{header}UTF-8 {offset + 1}–{end}/{len(payload)} bytes\n\n{text}"
            offset = end


def notify(event, context):
    sns = boto3.client("sns", region_name=event["region"])
    response = boto3.client("s3", region_name=event["region"]).get_object(
        Bucket=event["bucket"], Key=event["key"]
    )
    with response["Body"] as body:
        for batch in envelopes(body.read()):
            for message in messages(event["region"], batch):
                sns.publish(TopicArn=event["topic"], Subject="継手API Lambda障害", Message=message)
                time.sleep(0.15)
