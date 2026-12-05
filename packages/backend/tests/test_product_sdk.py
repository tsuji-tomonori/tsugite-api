"""公開商品から生成したSDKを実際のポータル入口で検証する。"""

from pathlib import Path

import pytest

from tests.support.catalog import approved, headers, invocation_headers


def test_generated_product_client(portal, monkeypatch):
    """公開仕様から同一コードを生成し、承認済み環境だけ在庫照会が成功する。"""
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "frontend/src/web_app"))
    from content.product_sdk import generate

    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    key, url, _ = approved(portal, owner, user)
    asset = portal.get(url, headers=user).raise_for_status().json()
    token = invocation_headers(portal, user)["Authorization"].removeprefix("Bearer ")
    source = generate(asset)
    assert source == generate(
        {**asset, "spec": {**asset["spec"], "servers": [{"url": "https://private.invalid"}]}}
    )
    assert token not in source and "private.invalid" not in source
    namespace = {}
    exec(compile(source, "tsugite_client.py", "exec"), namespace)
    assert (namespace["PRODUCT"], namespace["RELEASE"], namespace["API_VERSION"]) == (
        asset["slug"],
        asset["releases"][0]["number"],
        asset["spec"]["info"]["version"],
    )
    client = namespace["Client"]
    result = client(portal, "sandbox", "finance", token).get_items()
    assert (
        result.status_code == 200
        and result.request.url.path == f"/api/invoke/{asset['slug']}/sandbox/finance/items"
    )
    denied = client(portal, "production", "finance", token).get_items()
    assert denied.status_code == 403
    assert "def get_items(" not in generate({**asset, "allowed_operations": []})
    with pytest.raises(ValueError, match="公開版"):
        generate({**asset, "published": False})
