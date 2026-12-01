"""公開先URLの登録と外部APIへの転送を形式仕様の履歴に沿って検証する。"""

import socket

import httpx
import pytest
from app.integrations import upstream

from tests.support.catalog import FORM, headers, invocation_headers, publish_asset
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("publictargets"))
def test_public_destination(states, portal, monkeypatch):
    """指定URLで公開と呼び出しを行い、内部IPへの名前解決に変わった場合は転送を止める。"""
    provider = headers(portal, "provider")
    user = headers(portal, "consumer")
    base = "https://public.example.org:8443/v1"
    form = {**FORM, "targets": {"sandbox": base}, "base_path": "/stock"}
    sent = []
    addresses = ["1.1.1.1"]

    def resolve(host, port, **kwargs):
        assert (host, port) == ("public.example.org", 8443)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in addresses]

    def handle(request):
        sent.append(request)
        assert request.url.host == "1.1.1.1" and request.url.port == 8443
        assert request.headers["host"] == "public.example.org:8443"
        assert request.extensions["sni_hostname"] == "public.example.org"
        assert (
            not {"authorization", "cookie", "x-tsugite-project", "x-tsugite-subject", "x-api-key"}
            & request.headers.keys()
        )
        if request.method == "HEAD":
            assert request.url.path == "/v1"
            return httpx.Response(405)
        assert request.url.path == "/v1/stock/items" and request.url.params.get_list("x") == ["a", "b"]
        return httpx.Response(200, json={"source": "public"})

    monkeypatch.setattr(upstream.socket, "getaddrinfo", resolve)
    monkeypatch.setattr(
        upstream, "https_client", lambda _: httpx.Client(transport=httpx.MockTransport(handle))
    )
    for step in states[1:]:
        operation = step["operation"]
        if operation == "invalidUrl":
            reply = portal.post(
                "/api/apis",
                headers=provider,
                json={**form, "targets": {"sandbox": "http://public.example.org"}},
            )
        elif operation == "register":
            reply = portal.post("/api/apis", headers=provider, json=form)
            url = "/api/apis/" + reply.json()["id"]
            assert portal.get(url, headers=provider).json()["bindings"] == form["targets"]
        elif operation == "publish":
            reply = publish_asset(portal, url, provider)
            assert [r.method for r in sent] == ["HEAD"]
            right = (
                portal.post(
                    url + "/requests",
                    headers=user,
                    json={"project": "finance", "environment": "sandbox", "reason": "動作確認"},
                )
                .raise_for_status()
                .json()
            )
            portal.post(
                "/api/requests/" + right["id"],
                headers=provider,
                json={"action": "approve", "revision": right["revision"], "reason": "確認"},
            ).raise_for_status()
            credential = invocation_headers(portal, user)
        else:
            if not step["publicAddress"]:
                addresses.append("10.0.0.1")
            count = len(sent)
            reply = portal.get(
                "/api/invoke/stock-lookup/sandbox/finance/items?x=a&x=b", headers=credential
            )
            assert len(sent) - count == int(step["forwarded"])
            if step["forwarded"]:
                assert reply.json() == {"source": "public"}
        assert reply.status_code == step["response"], reply.text
