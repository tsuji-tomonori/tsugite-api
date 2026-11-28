"""接続時のDNSとTLS、プライベート経路の中継、配備時の応答検証を確認する。"""

import json
import socket
from io import BytesIO
from unittest.mock import Mock

import pytest
from app.core.config import Target
from app.integrations import endpoint_http as endpoint
from app.integrations import sample_check, upstream
from fastapi import HTTPException, Response


def test_public_https_connects_to_verified_address(monkeypatch):
    """解決した公開IPに接続し、元のホストでTLSを検証してステージ・操作・クエリを送る。"""
    client, tls, raw = Mock(), Mock(), Mock()
    monkeypatch.setattr(endpoint.http.client, "HTTPSConnection", Mock(return_value=client))
    monkeypatch.setattr(endpoint.ssl, "create_default_context", Mock(return_value=tls))
    monkeypatch.setattr(
        socket, "getaddrinfo", Mock(return_value=[(None, None, None, None, ("1.1.1.1", 443))])
    )
    connect = Mock(return_value=raw)
    monkeypatch.setattr(socket, "create_connection", connect)
    client.getresponse.return_value.status = 201
    client.getresponse.return_value.read.return_value = b"ok"
    client.getresponse.return_value.getheader.return_value = "text/plain"
    assert endpoint.exchange("https://api.example.org/v1", "POST", "/items", "a=1", b"{}", {}) == (
        201,
        b"ok",
        "text/plain",
    )
    connect.assert_called_once_with(("1.1.1.1", 443), timeout=12)
    tls.wrap_socket.assert_called_once_with(raw, server_hostname="api.example.org")
    client.request.assert_called_once_with("POST", "/v1/items?a=1", body=b"{}", headers={})
    client.close.assert_called_once()


def test_public_https_requires_public_address(monkeypatch):
    """公開用URLが内部に解決された場合は業務要求を送る前に終了する。"""
    monkeypatch.setattr(
        socket, "getaddrinfo", Mock(return_value=[(None, None, None, None, ("127.0.0.1", 443))])
    )
    with pytest.raises(ValueError, match="グローバル"):
        endpoint.exchange("https://api.example.org", "GET", "/", "", b"", {})
    with pytest.raises(ValueError, match="プライベート"):
        endpoint.exchange("https://example.org", "GET", "/", "", b"", {}, private=True)


def test_private_relay_returns_original_payload(monkeypatch):
    """バックエンドと中継関数を往復して、認証対象のヘッダー・クエリ・バイナリ本文を保存する。"""
    address = "https://abcdefghij.execute-api.ap-northeast-1.amazonaws.com/sample"
    target = Target(kind="private_https", owner="supply", environment="sandbox", address=address)
    backend = Mock()
    monkeypatch.setenv("PRIVATE_UPSTREAM_FUNCTION", "relay")
    monkeypatch.setattr(upstream, "aws", lambda _: backend)
    send = Mock(return_value=(200, b"result", "text/plain"))
    monkeypatch.setattr(endpoint, "exchange", send)

    def invoke(FunctionName, Payload):
        assert FunctionName == "relay"
        return {
            "Payload": BytesIO(json.dumps(endpoint.private_handler(json.loads(Payload), None)).encode())
        }

    backend.invoke.side_effect = invoke
    reply = upstream.dispatch(target, "POST", "/items", "k=1", b"\xff", {"x-request-id": "id"})
    assert reply.status_code == 200 and reply.body == b"result"
    send.assert_called_once_with(
        address,
        "POST",
        "/items",
        "k=1",
        b"\xff",
        {"x-request-id": "id"},
        private=True,
        signed_sample=False,
    )
    backend.invoke.side_effect = None
    backend.invoke.return_value = {"FunctionError": "Unhandled"}
    with pytest.raises(HTTPException, match="プライベートAPI"):
        upstream.dispatch(target, "GET", "/", "", b"", {})


def test_sample_check_requires_expected_record_from_both_routes(monkeypatch):
    """配備時検査は両経路で同じ在庫を確認し、エラーや別の応答で配備を失敗させる。"""
    for key in ("PUBLIC_SAMPLE_URL", "PRIVATE_SAMPLE_URL"):
        monkeypatch.setenv(key, "https://abcdefghij.execute-api.ap-northeast-1.amazonaws.com/sample")
    good = Response(b'{"sku":"TS-01","stock":12}')
    send = Mock(return_value=good)
    monkeypatch.setattr(sample_check, "dispatch", send)
    sample_check.handler({}, None)
    assert [c.args[0].kind for c in send.call_args_list] == ["https", "private_https"]
    send.side_effect = [good, Response(b"{}", status_code=403)]
    with pytest.raises(RuntimeError, match="private_https"):
        sample_check.handler({}, None)
