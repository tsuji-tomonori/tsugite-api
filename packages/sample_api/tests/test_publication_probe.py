"""環境直下での公開前接続確認を検証する。"""

import pytest


@pytest.mark.parametrize(
    "environment",
    [
        pytest.param("sandbox", marks=pytest.mark.case_detail("検証環境の登録URLを確認する")),
        pytest.param("staging", marks=pytest.mark.case_detail("準本番環境の登録URLを確認する")),
        pytest.param("production", marks=pytest.mark.case_detail("本番環境の登録URLを確認する")),
    ],
)
@pytest.mark.parametrize(
    "suffix",
    [
        pytest.param(
            "", id="registered", marks=pytest.mark.case_detail("登録した末尾スラッシュなしのURLを使う")
        ),
        pytest.param(
            "/", id="slash", marks=pytest.mark.case_detail("末尾スラッシュ付きでも直接応答する")
        ),
    ],
)
@pytest.mark.usefixtures("lambda_event_loop")
def test_sample_publication_probe(monkeypatch, environment, suffix):
    """環境名だけの接続確認には転送先を示さず、本文なしの成功を返す。"""
    from runpy import run_path

    from sample_api import main

    monkeypatch.setenv("SAMPLE_GATEWAY_PREFIX", "/" + environment)
    entrypoint = run_path(main.__file__)["handler"]
    path = "/" + environment + suffix
    result = entrypoint(
        {
            "version": "2.0",
            "rawPath": path,
            "headers": {},
            "requestContext": {"http": {"method": "HEAD", "path": path, "sourceIp": "127.0.0.1"}},
        },
        None,
    )
    assert result["statusCode"] == 204, "[publication.probe-status] 環境直下で204を返す"
    assert "location" not in result["headers"] and not result["body"]
