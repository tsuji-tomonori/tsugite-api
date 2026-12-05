"""接続確認の後、呼び出し情報をLambdaへ渡して応答を返す。"""

import io
import json
from types import SimpleNamespace

import httpx
from app.core.config import Target
from app.integrations import upstream


def test_lambda_adapter(monkeypatch):
    """接続確認の後、呼び出し情報をLambdaへ渡して応答を返す"""
    calls = []

    def invoke(**kwargs):
        calls.append(kwargs)
        return {
            "Payload": io.BytesIO(
                json.dumps(
                    {
                        "statusCode": 200,
                        "headers": {"content-type": "application/json"},
                        "body": '{"ok":true}',
                    }
                ).encode()
            )
        }

    monkeypatch.setattr(upstream, "aws", lambda _: SimpleNamespace(invoke=invoke))
    target = Target(owner="supply", environment="sandbox", kind="lambda", address="test-function")
    upstream.probe(target)
    reply = upstream.dispatch(target, "GET", "/items", "x=1", b"", {"x-request-id": "test"})
    assert calls[0]["InvocationType"] == "DryRun"
    assert json.loads(calls[1]["Payload"])["rawPath"] == "/items"
    assert reply.status_code == 200 and json.loads(bytes(reply.body))["ok"]


def test_https_adapter(monkeypatch):
    """クエリと認証情報を保持してHTTPSの接続先に転送する"""
    sent = []

    def upstream_handler(request):
        sent.append(request)
        return httpx.Response(200, json={"ok": True})

    real_client = httpx.Client
    monkeypatch.setattr(
        upstream.httpx,
        "Client",
        lambda **opts: real_client(transport=httpx.MockTransport(upstream_handler), **opts),
    )
    secret = SimpleNamespace(get_secret_value=lambda **kwargs: {"SecretString": "unit-test-only"})
    monkeypatch.setattr(upstream, "aws", lambda _: secret)
    target = Target(
        owner="supply",
        environment="sandbox",
        kind="https",
        address="https://backend.invalid/v1",
        secret_arn="test",
    )
    upstream.probe(target)
    reply = upstream.dispatch(target, "POST", "/items", "x=1&x=2", b"data", {"x-request-id": "test"})
    assert sent[0].method == "HEAD"
    assert sent[1].url.params.get_list("x") == ["1", "2"]
    assert (
        sent[1].url.path == "/v1/items" and sent[1].headers["authorization"] == "Bearer unit-test-only"
    )
    assert reply.status_code == 200


def test_failed_probe_keeps_draft(portal, monkeypatch):
    """接続確認に失敗したAPIは下書きのまま残る"""
    import asyncio
    from runpy import run_path

    from app.core.config import settings
    from sample_api import main

    from tests.support.catalog import FORM, headers, publish_asset

    target = settings()["targets"]["sample-sandbox"]
    target.update(kind="https", address="https://sample.invalid/sandbox")
    owner = headers(portal, "provider")
    key = portal.post("/api/apis", json=FORM, headers=owner).json()["id"]
    calls = []

    def redirect(request):
        calls.append((request.method, str(request.url)))
        return httpx.Response(307, headers={"location": "https://elsewhere.invalid/"})

    client = httpx.Client
    monkeypatch.setattr(
        upstream, "https_client", lambda _: client(transport=httpx.MockTransport(redirect))
    )
    assert publish_asset(portal, f"/api/apis/{key}", owner).status_code == 502
    assert calls == [("HEAD", target["address"])]
    current = portal.get("/api/apis/" + key, headers=owner).raise_for_status().json()
    assert not current["published"]

    monkeypatch.setenv("SAMPLE_GATEWAY_PREFIX", "/sandbox")
    sample = run_path(main.__file__)["handler"]

    def recovered(request):
        path = request.url.path
        event = {
            "version": "2.0",
            "rawPath": path,
            "headers": {},
            "requestContext": {
                "http": {"method": request.method, "path": path, "sourceIp": "127.0.0.1"}
            },
        }
        with asyncio.Runner() as runner:
            runner.get_loop()
            result = sample(event, None)
        assert result["statusCode"] == 204
        return httpx.Response(result["statusCode"])

    monkeypatch.setattr(
        upstream, "https_client", lambda _: client(transport=httpx.MockTransport(recovered))
    )
    accepted = portal.post(
        f"/api/apis/{key}/publication-decisions",
        headers=headers(portal, "admin"),
        json={"approved": True, "reason": "接続の復旧を確認", "revision": current["revision"]},
    )
    assert accepted.raise_for_status().json()["published"]


def test_sample_gateway_signed_forwarding(monkeypatch):
    """公開確認と業務操作の両方で署名し、環境パス・重複クエリ・本文を保持する。"""
    for name, value in {
        "AWS_REGION": "ap-northeast-1",
        "AWS_ACCESS_KEY_ID": "testing",
        "AWS_SECRET_ACCESS_KEY": "testing",
        "AWS_SESSION_TOKEN": "session",
    }.items():
        monkeypatch.setenv(name, value)
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"received": True})

    client = httpx.Client
    monkeypatch.setattr(
        upstream, "https_client", lambda _: client(transport=httpx.MockTransport(handle))
    )
    target = Target(
        owner="supply",
        environment="sandbox",
        kind="https",
        sign_gateway=True,
        address="https://abc1234567.execute-api.ap-northeast-1.amazonaws.com/sandbox",
    )
    upstream.probe(target)
    reply = upstream.dispatch(target, "POST", "/items", "x=a+b&x=2", b"data", {})
    assert reply.status_code == 200
    assert [(r.method, r.url.path) for r in requests] == [
        ("HEAD", "/sandbox"),
        ("POST", "/sandbox/items"),
    ]
    for request in requests:
        assert request.headers["authorization"].startswith("AWS4-HMAC-SHA256 Credential=testing/")
        assert "/ap-northeast-1/execute-api/aws4_request" in request.headers["authorization"]
        assert request.headers["x-amz-security-token"] == "session"
    assert requests[1].url.query == b"x=a%20b&x=2" and requests[1].content == b"data"


def test_signing_rejects_untrusted_gateway(monkeypatch):
    """署名を有効にして別ホストを登録すると、認証情報を使う前に設定を拒否する。"""
    import pytest
    from pydantic import ValidationError

    monkeypatch.setenv("AWS_REGION", "ap-northeast-1")
    with pytest.raises(ValidationError, match="同一リージョン"):
        Target(
            owner="supply",
            environment="sandbox",
            kind="https",
            sign_gateway=True,
            address="https://outside.example/sandbox",
        )


def test_public_url_validation():
    """公開ホストと公開IPのHTTPS URLを許可し、秘密値・内部IP・不正なポートを登録時に拒否する。"""
    import pytest
    from app.core.public_url import validate_public_url

    for url in ("https://public.example.org/v1", "https://1.1.1.1", "https://[2606:4700:4700::1111]"):
        validate_public_url(url)
    for url in (
        "https://user@public.example.org",
        "https://public.example.org/?key=secret",
        "https://public.example.org/#fragment",
        "https://public.example.org:99999",
        "https://public.example.org:0",
        "https://localhost",
        "https://name.internal",
        "https://127.0.0.1",
        "https://169.254.169.254",
        "https://224.0.0.1",
        "https://[::1]",
        "https://[64:ff9b::1]",
        "https://[2002:0a00::1]",
        "https://[2606:4700:4700::1111]extra",
        "https://public.example.org/a b",
    ):
        with pytest.raises(ValueError, match=".+"):
            validate_public_url(url)
