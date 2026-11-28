"""商品に保存した公開・プライベート接続先と転送先を照合する。"""

from unittest.mock import Mock

from app.apis import gateway
from app.apis.catalog import publish
from app.core.config import Target
from app.core.upstream_targets import resolve_target
from fastapi.responses import JSONResponse

from tests.support.catalog import FORM, headers, invocation_headers, publish_asset


def test_portal_target_changes_require_valid_fields(portal):
    """新規商品はベースパスと接続先を必須とし、不正なプライベート接続先を拒否する。"""
    owner = headers(portal, "provider")
    for patch in (
        {"base_path": ""},
        {"targets": {}},
        {"targets": {"sandbox": ""}},
        {"targets": {"sandbox": "private+https://example.org/stage"}},
    ):
        assert portal.post("/api/apis", headers=owner, json=FORM | patch).status_code == 422
    missing = {k: v for k, v in FORM.items() if k != "base_path"}
    assert portal.post("/api/apis", headers=owner, json=missing).status_code == 422


def test_approved_private_target_routes_to_selected_environment(portal, monkeypatch):
    """公開後、利用を許可した環境のプライベートURLとベースパスに転送する。"""
    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    address = "https://abcdefghij.execute-api.ap-northeast-1.amazonaws.com/sample"
    targets = {"sandbox": "private+" + address, "production": "https://api.example.org/v1"}
    data = FORM | {"targets": targets, "base_path": "/warehouse-stock"}
    asset = portal.post("/api/apis", headers=owner, json=data).raise_for_status().json()["id"]
    url = "/api/apis/" + asset
    probe = Mock()
    monkeypatch.setattr(publish, "probe", probe)
    publish_asset(portal, url, owner).raise_for_status()
    assert {call.args[0].kind for call in probe.call_args_list} == {"public_https", "private_https"}
    assert portal.get(url, headers=owner).json()["bindings"] == targets
    call = invocation_headers(portal, user)
    invoke_url = f"/api/invoke/{asset}/sandbox/finance/items"
    send = Mock(return_value=JSONResponse({"sample": True}))
    monkeypatch.setattr(gateway, "dispatch", send)
    assert portal.get(invoke_url, headers=call).status_code == 403
    send.assert_not_called()
    grant = (
        portal.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "検証"},
        )
        .raise_for_status()
        .json()
    )
    portal.post(
        "/api/requests/" + grant["id"],
        headers=owner,
        json={"action": "approve", "revision": grant["revision"], "reason": "許可"},
    ).raise_for_status()
    assert portal.get(invoke_url, headers=call).raise_for_status().json() == {"sample": True}
    target, method, path, *_ = send.call_args.args
    assert (target.kind, target.address, method, path) == (
        "private_https",
        address,
        "GET",
        "/warehouse-stock/items",
    )


def test_only_matching_owner_environment_and_route_reuse_sample_signature():
    """サンプルの署名は所有者・環境・プライベート経路が一致したときだけ使用する。"""
    address = "https://abcdefghij.execute-api.ap-northeast-1.amazonaws.com/sample"
    sample = Target(
        owner="supply", environment="sandbox", kind="private_https", address=address, sign_gateway=True
    )
    bindings = {"private-stock-sandbox": sample}
    signed = resolve_target(bindings, "private+" + address, "supply", "sandbox")
    assert signed is sample
    for key, owner, env in (
        (address, "supply", "sandbox"),
        ("private+" + address, "finance", "sandbox"),
        ("private+" + address, "supply", "production"),
    ):
        assert not resolve_target(bindings, key, owner, env).sign_gateway
