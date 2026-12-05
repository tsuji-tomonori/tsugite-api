"""環境直下での公開前接続確認を検証する。"""

import pytest


@pytest.mark.usefixtures("lambda_event_loop")
def test_sample_publication_probe(monkeypatch):
    """環境名だけの接続確認には転送先を示さず、本文なしの成功を返す。"""
    from runpy import run_path

    from sample_api import main

    monkeypatch.setenv("SAMPLE_GATEWAY_PREFIX", "/sandbox")
    entrypoint = run_path(main.__file__)["handler"]
    path = "/sandbox"
    result = entrypoint(
        {
            "version": "2.0",
            "rawPath": path,
            "headers": {},
            "requestContext": {"http": {"method": "HEAD", "path": path, "sourceIp": "127.0.0.1"}},
        },
        None,
    )
    assert result["statusCode"] == 204
    assert "location" not in result["headers"] and not result["body"]
