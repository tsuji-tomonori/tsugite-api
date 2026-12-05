"""S3に届いた障害ログをファイル単位で日本語の運用メールにまとめる。"""

import gzip
import json
import os
import re
import zlib
from datetime import UTC, datetime, timedelta, timezone
from urllib.parse import quote, unquote_plus
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError

SNS_BYTES = 256 * 1024
JST = timezone(timedelta(hours=9))
LABELS = {
    "status": "HTTPステータス",
    "method": "HTTPメソッド",
    "route": "経路",
    "reason": "理由",
    "errorType": "例外",
    "errorMessage": "例外メッセージ",
    "message": "メッセージ",
    "lambda_name": "関数",
    "request_id": "リクエストID",
    "trace_id": "追跡ID",
    "stackTrace": "例外発生箇所",
    "upstream_http": "接続先HTTP応答",
    "location": "転送先",
    "url": "URL",
    "lambda_request_id": "Lambda実行ID",
}
PRIVATE_KEYS = {"authorization", "cookie", "set-cookie", "password", "secret", "token", "x-api-key"}


def envelopes(data):
    while data:
        member = zlib.decompressobj(16 + zlib.MAX_WBITS)
        payload = member.decompress(data)
        if not member.eof:
            raise gzip.BadGzipFile("ログのgzipデータが途中で終了しました")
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


def render_fields(value, indent=""):
    if isinstance(value, dict):
        for key, child in value.items():
            if child is None:
                continue
            label = LABELS.get(key, key)
            normalized = key.casefold().replace("_", "-")
            if normalized in PRIVATE_KEYS or normalized.endswith(("-token", "-password", "-secret")):
                yield f"{indent}{label}　[非表示]"
            elif isinstance(child, (dict, list)):
                yield f"{indent}{label}"
                yield from render_fields(child, indent + "  ")
            else:
                yield f"{indent}{label}　{child}"
    elif isinstance(value, list):
        for child in value:
            yield from render_fields(child, indent)
    else:
        yield f"{indent}{value}"


def invocation_id(record):
    if not isinstance(record, dict):
        return None
    platform = record.get("record")
    value = record.get("lambda_request_id") or record.get("requestId")
    if not value and isinstance(platform, dict):
        value = platform.get("requestId")
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        return value
    return None


def related_logs(logs, group, stream, request_id, timestamp):
    fields = ("$.lambda_request_id", "$.requestId", "$.record.requestId")
    selector = " || ".join(f'({field} = "{request_id}")' for field in fields)
    pages = logs.get_paginator("filter_log_events").paginate(
        logGroupName=group,
        logStreamNames=[stream],
        filterPattern="{ " + selector + " }",
        startTime=timestamp - 900_000,
        endTime=timestamp + 900_001,
    )
    for page in pages:
        yield from page["events"]


def batch_mail(data, region, bucket, key, logs=None):
    parts = []
    size = 0
    count = 0
    shown = 0
    link = (
        f"https://{region}.console.aws.amazon.com/s3/object/{quote(bucket, safe='')}"
        f"?region={region}&prefix={quote(key, safe='')}"
    )
    batches = list(envelopes(data))
    seen = {entry["id"] for batch in batches for entry in batch["logEvents"]}
    fetched = set()
    for batch in batches:
        url = stream_url(region, batch["logGroup"], batch["logStream"])
        for entry in batch["logEvents"]:
            count += 1
            try:
                record = json.loads(entry["message"])
            except json.JSONDecodeError:
                record = entry["message"]
            when = datetime.fromtimestamp(entry["timestamp"] / 1000, UTC).astimezone(JST)
            summary = [
                f"【{count}】{when:%Y-%m-%d %H:%M:%S} JST",
                f"イベントID　{entry['id']}",
                *render_fields(record),
            ]
            request_id = invocation_id(record)
            invocation = (batch["logGroup"], batch["logStream"], request_id)
            if logs is not None and request_id and invocation not in fetched:
                fetched.add(invocation)
                for item in related_logs(logs, *invocation, entry["timestamp"]):
                    if item["eventId"] in seen:
                        continue
                    related = json.loads(item["message"])
                    if invocation_id(related) == request_id:
                        seen.add(item["eventId"])
                        moment = datetime.fromtimestamp(item["timestamp"] / 1000, UTC).astimezone(JST)
                        summary.extend(
                            [
                                f"同じLambda実行の記録　{moment:%Y-%m-%d %H:%M:%S} JST",
                                f"イベントID　{item['eventId']}",
                                *render_fields(related),
                            ]
                        )
            summary.append(f"ログストリーム　{url}")
            section = "\n".join(summary)
            length = len(section.encode()) + 2
            if size + length <= SNS_BYTES - len(link.encode()) - 1024:
                parts.append(section)
                size += length
                shown += 1
    if not count:
        return None
    subject = f"【継手API】障害ログ {count}件"
    header = f"障害ログ {count}件を検知しました。"
    if shown < count:
        header += f" 本文上限のため{count - shown}件の詳細を省略しました。"
    return subject, "\n\n".join([header, *parts, f"元の記録（S3・7日間保存）\n{link}"])


def was_notified(tags):
    return any(tag["Key"] == "notified" and tag["Value"] == "true" for tag in tags)


def claim_file(s3, target):
    marker = {"Bucket": target["Bucket"], "Key": "mail-locks/" + target["Key"]}
    owner = uuid4().hex.encode()
    try:
        response = s3.put_object(**marker, Body=owner, IfNoneMatch="*")
    except ClientError as error:
        if error.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
            raise
        current = s3.head_object(**marker)
        expiry = current["LastModified"] + timedelta(seconds=130)
        if current["Metadata"].get("retry") != "yes" and datetime.now(UTC) < expiry:
            raise RuntimeError("同じファイルの通知を処理中です") from error
        response = s3.put_object(**marker, Body=owner, IfMatch=current["ETag"])
    return marker, response["ETag"]


def notify(event, context):
    if event.get("Event") == "s3:TestEvent":
        return
    region = os.environ["AWS_REGION"]
    topic = os.environ["ALERT_TOPIC"]
    s3 = boto3.client("s3", region_name=region)
    sns = boto3.client("sns", region_name=region)
    logs = boto3.client("logs", region_name=region)
    for item in event["Records"]:
        bucket = item["s3"]["bucket"]["name"]
        key = unquote_plus(item["s3"]["object"]["key"])
        target = {"Bucket": bucket, "Key": key}
        tags = s3.get_object_tagging(**target)["TagSet"]
        if was_notified(tags):
            continue
        with s3.get_object(**target)["Body"] as body:
            mail = batch_mail(body.read(), region, bucket, key, logs)
        if mail:
            subject, message = mail
            marker, etag = claim_file(s3, target)
            tags = s3.get_object_tagging(**target)["TagSet"]
            if was_notified(tags):
                continue
            try:
                sns.publish(TopicArn=topic, Subject=subject, Message=message)
            except Exception:
                s3.put_object(**marker, Body=b"retry", Metadata={"retry": "yes"}, IfMatch=etag)
                raise
            s3.put_object_tagging(
                **target,
                Tagging={
                    "TagSet": [
                        *[tag for tag in tags if tag["Key"] != "notified"],
                        {"Key": "notified", "Value": "true"},
                    ]
                },
            )
