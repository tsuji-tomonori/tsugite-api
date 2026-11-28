"""提供元APIへのリクエストを送信する。"""

import base64
import json
import os
import ssl
from functools import lru_cache

import boto3
import httpx
from app.core.config import Target
from app.integrations.endpoint_http import MAX_BODY, exchange
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.config import Config
from fastapi import HTTPException, Response


@lru_cache
def aws(service):
    return boto3.client(
        service, config=Config(connect_timeout=2, read_timeout=15, retries={"total_max_attempts": 1})
    )


def auth_headers(target: Target) -> dict[str, str]:
    if not target.secret_arn:
        return {}
    #: 秘密情報の保管（Secrets Manager） / 秘密情報の値を取得
    secret = aws("secretsmanager").get_secret_value(SecretId=target.secret_arn)["SecretString"]
    return {"authorization": "Bearer " + secret}


def https_client(timeout: float) -> httpx.Client:
    ca = os.getenv("SSL_CERT_FILE")
    return httpx.Client(
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        verify=ssl.create_default_context(cafile=ca) if ca else True,
    )


def gateway_headers(target, method, url, body, headers):
    headers = {**headers, **auth_headers(target)}
    if target.sign_gateway:
        session = boto3.Session()
        request = AWSRequest(method=method, url=url, data=body, headers=headers)
        signer = SigV4Auth(
            session.get_credentials().get_frozen_credentials(), "execute-api", session.region_name
        )
        signer.add_auth(request)
        return dict(request.headers.items())
    return headers


def configured_exchange(target, method, path, query, body, headers):
    if target.kind == "public_https":
        return exchange(target.address, method, path, query, body, headers)
    payload = {
        "address": target.address,
        "signed_sample": target.sign_gateway,
        "method": method,
        "path": path,
        "query": query,
        "body": base64.b64encode(body).decode(),
        "headers": headers,
    }
    #: 接続先関数の実行（Lambda） / プライベートAPIの中継関数を呼び出す
    result = aws("lambda").invoke(
        FunctionName=os.environ["PRIVATE_UPSTREAM_FUNCTION"], Payload=json.dumps(payload).encode()
    )
    if result.get("FunctionError"):
        raise HTTPException(502, "プライベートAPIと通信できませんでした")
    reply = json.load(result["Payload"])
    return reply["status"], base64.b64decode(reply["body"]), reply["media"]


def probe(target: Target) -> None:
    """Check connectivity before advertising a target. Never invoke its business operation."""
    try:
        if target.kind == "lambda":
            #: 接続先関数の実行（Lambda） / 接続先関数を実行する権限を確認
            aws("lambda").invoke(FunctionName=target.address, InvocationType="DryRun")
        elif target.kind in {"public_https", "private_https"}:
            status, _, _ = configured_exchange(target, "HEAD", "/", "", b"", {})
            if status >= 400 and status not in (404, 405):
                raise ValueError("接続先の状態を確認してください")
        elif target.kind == "https":
            with https_client(4) as client:
                headers = gateway_headers(target, "HEAD", target.address, b"", {})
                reply = client.head(target.address, headers=headers)
                if reply.status_code not in (404, 405):
                    reply.raise_for_status()
    except Exception as exc:
        raise HTTPException(502, "接続先または接続権限を確認してください") from exc


def dispatch(target: Target, method: str, path: str, query: str, body: bytes, headers: dict) -> Response:
    if target.kind in {"public_https", "private_https"}:
        return response(*configured_exchange(target, method, path, query, body, headers))
    if target.kind == "demo":
        from fastapi.testclient import TestClient
        from sample_api.main import PRODUCTS, app

        if path.split("/", 2)[1] in PRODUCTS:
            with TestClient(app) as client:
                result = client.request(
                    method,
                    path + ("?" + query if query else ""),
                    content=body,
                    headers={"content-type": headers.get("content-type", "application/json")},
                )
            return response(result.status_code, result.content, result.headers["content-type"])
        payload = json.dumps(
            {
                "project": headers["x-tsugite-project"],
                "method": method,
                "path": path,
                "environment": target.environment,
            },
            ensure_ascii=False,
        ).encode()
        return response(200, payload, "application/json")
    if target.kind == "https":
        url = target.address.rstrip("/") + path + ("?" + query if query else "")
        headers = gateway_headers(target, method, url, body, headers)
        with https_client(12) as client:
            with client.stream(method, url, headers=headers, content=body) as r:
                data = bytearray()
                for chunk in r.iter_bytes():
                    data.extend(chunk)
                    if len(data) > MAX_BODY:
                        raise HTTPException(502, "応答サイズが上限を超えました")
                return response(r.status_code, bytes(data), r.headers.get("content-type", ""))
    event = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": query,
        "headers": headers,
        "requestContext": {
            "domainName": "tsugite.internal",
            "stage": "$default",
            "requestId": headers["x-request-id"],
            "http": {"method": method, "path": path, "sourceIp": "127.0.0.1", "protocol": "HTTP/1.1"},
        },
        "body": base64.b64encode(body).decode(),
        "isBase64Encoded": True,
    }
    #: 接続先関数の実行（Lambda） / 接続先関数を呼び出す
    result = aws("lambda").invoke(FunctionName=target.address, Payload=json.dumps(event).encode())
    if result.get("FunctionError"):
        raise HTTPException(502, "接続先でエラーが発生しました")
    data = json.load(result["Payload"])
    payload = (
        base64.b64decode(data.get("body", ""))
        if data.get("isBase64Encoded")
        else data.get("body", "").encode()
    )
    return response(
        int(data["statusCode"]),
        payload,
        {k.lower(): v for k, v in data.get("headers", {}).items()}.get("content-type", ""),
    )


def response(status: int, body: bytes, media: str) -> Response:
    if len(body) > MAX_BODY:
        raise HTTPException(502, "応答サイズが上限を超えました")
    kind = media.partition(";")[0].strip().lower()
    if kind not in {"application/json", "application/problem+json", "text/plain"}:
        kind = "application/octet-stream"
    return Response(
        content=body,
        status_code=status,
        media_type=kind,
        headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": "sandbox; default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )
