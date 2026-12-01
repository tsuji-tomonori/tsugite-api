"""提供元APIへのリクエストを送信する。"""

import base64
import json
import os
import socket
import ssl
from functools import lru_cache
from ipaddress import ip_address
from urllib.parse import quote, urlencode

import boto3
import httpx
from app.core.config import Target
from app.core.public_url import PublicTarget, public_ip
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.config import Config
from fastapi import HTTPException, Response

MAX_BODY = 2_000_000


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


def sign_gateway_request(request: httpx.Request) -> httpx.Request:
    """送信時のURLと本文を使い、サンプルAPIへのリクエストに署名する。"""
    session = boto3.Session()
    credentials = session.get_credentials()
    if credentials is None:
        raise RuntimeError("API Gatewayの署名に必要な実行ロールを取得できません")
    if request.url.query:
        query = urlencode(request.url.params.multi_items(), quote_via=quote)
        request.url = request.url.copy_with(query=query.encode("ascii"))
    signed = AWSRequest(
        method=request.method,
        url=str(request.url),
        data=request.content,
        headers={
            k: v for k, v in request.headers.items() if k.startswith("x-tsugite-") or k == "x-request-id"
        },
    )
    SigV4Auth(credentials.get_frozen_credentials(), "execute-api", os.environ["AWS_REGION"]).add_auth(
        signed
    )
    request.headers.update(dict(signed.headers.items()))
    return request


def pin_public_request(request: httpx.Request) -> httpx.Request:
    """公開IPだけに接続し、TLSの証明書とHostには元のホスト名を使う。"""
    hostname = request.url.raw_host.decode("ascii")
    records = socket.getaddrinfo(hostname, request.url.port or 443, type=socket.SOCK_STREAM)
    addresses = [ip_address(str(record[4][0])) for record in records]
    if not addresses or not all(public_ip(address) for address in addresses):
        raise ValueError("公開IPアドレスに解決できない接続先です")
    request.extensions["sni_hostname"] = hostname
    request.url = request.url.copy_with(host=str(addresses[0]))
    return request


def probe(target: Target) -> None:
    """Check connectivity before advertising a target. Never invoke its business operation."""
    try:
        if target.kind == "lambda":
            #: 接続先関数の実行（Lambda） / 接続先関数を実行する権限を確認
            aws("lambda").invoke(FunctionName=target.address, InvocationType="DryRun")
        elif target.kind == "https":
            with https_client(4) as client:
                headers = auth_headers(target)
                if isinstance(target, PublicTarget):
                    reply = client.head(target.address, auth=pin_public_request)
                elif target.sign_gateway:
                    reply = client.head(target.address, headers=headers, auth=sign_gateway_request)
                else:
                    reply = client.head(target.address, headers=headers)
                if reply.status_code not in (404, 405):
                    reply.raise_for_status()
    except Exception as exc:
        raise HTTPException(502, "接続先または接続権限を確認してください") from exc


def dispatch(target: Target, method: str, path: str, query: str, body: bytes, headers: dict) -> Response:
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
        if isinstance(target, PublicTarget):
            headers = {"content-type": headers.get("content-type", "application/json")}
            auth = pin_public_request
        else:
            headers = {**headers, **auth_headers(target)}
            auth = sign_gateway_request if target.sign_gateway else None
        url = target.address.rstrip("/") + path
        with https_client(12) as client:
            with client.stream(
                method,
                url,
                params=query,
                headers=headers,
                content=body,
                auth=auth,
            ) as r:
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
