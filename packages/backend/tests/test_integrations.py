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
    """公開済み商品のスキーマ更新後、307で同じ申請と旧版を保ち、復旧後だけ新版を掲載する。"""
    import asyncio
    from runpy import run_path

    from app.core.config import settings
    from sample_api import main

    from tests.support.catalog import FORM, SPEC, headers, publish_asset

    owner, admin, reader = (headers(portal, who) for who in ("provider", "admin", "consumer"))
    row = portal.post("/api/apis", json=FORM, headers=owner).raise_for_status().json()
    url = "/api/apis/" + row["id"]
    published = publish_asset(portal, url, owner, admin).raise_for_status().json()
    spec = {**SPEC, "paths": {**SPEC["paths"], "/stock": SPEC["paths"]["/items"]}}
    portal.put(
        url, params={"revision": published["revision"]}, headers=owner, json={**FORM, "spec": spec}
    ).raise_for_status()
    pending = portal.put(url + "/publication?published=true", headers=owner).raise_for_status().json()
    decision = {"approved": True, "reason": "更新した仕様を確認", "revision": pending["revision"]}

    monkeypatch.setenv("AWS_REGION", "ap-northeast-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    address = "https://abc1234567.execute-api.ap-northeast-1.amazonaws.com/sandbox"
    monkeypatch.setitem(
        settings()["targets"],
        "sample-sandbox",
        {
            "kind": "https",
            "environment": "sandbox",
            "owner": "supply",
            "address": address,
            "sign_gateway": True,
        },
    )
    monkeypatch.setenv("SAMPLE_GATEWAY_PREFIX", "/sandbox")
    sample = run_path(main.__file__)["handler"]
    calls = []
    redirecting = True

    def gateway(request):
        calls.append((request.method, str(request.url)))
        assert "/ap-northeast-1/execute-api/aws4_request" in request.headers["authorization"]
        if redirecting:
            return httpx.Response(307, headers={"location": "https://elsewhere.invalid/"})
        path = request.url.path
        event = {
            "version": "2.0",
            "rawPath": path,
            "headers": dict(request.headers),
            "requestContext": {
                "http": {"method": request.method, "path": path, "sourceIp": "127.0.0.1"}
            },
        }
        with asyncio.Runner() as runner:
            runner.get_loop()
            result = sample(event, None)
        assert result["statusCode"] == 204
        return httpx.Response(result["statusCode"], headers=result["headers"])

    client = httpx.Client
    monkeypatch.setattr(
        upstream.httpx, "Client", lambda **opts: client(transport=httpx.MockTransport(gateway), **opts)
    )
    approve = url + "/publication-decisions"
    assert portal.post(approve, headers=admin, json=decision).status_code == 502
    assert calls == [("HEAD", address)]
    draft = portal.get(url, headers=owner).raise_for_status().json()
    assert not draft["published"] and draft["publication_stage"] == pending["publication_stage"]
    assert draft["revision"] == pending["revision"] and [r["number"] for r in draft["releases"]] == [1]

    redirecting = False
    assert portal.post(approve, headers=admin, json=decision).raise_for_status().json()["published"]
    assert calls == [("HEAD", address), ("HEAD", address)]
    catalog = portal.get(url, headers=reader).raise_for_status().json()
    assert catalog["spec"] == spec and [r["number"] for r in catalog["releases"]] == [2, 1]
    assert catalog["releases"][0]["added"] == ["GET /stock"]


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
