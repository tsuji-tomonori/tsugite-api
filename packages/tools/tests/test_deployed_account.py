"""実環境テストで使う認証コード・配信元・利用者照合を検証する。"""

import pytest

from tests.e2e.deployed.account import (
    gateway_origin,
    is_test_consumer,
    portal_origin,
    totp,
    verify_scoped_write_status,
)


def test_totp_reference_vector() -> None:
    """RFC 6238 の公開テストベクトルから Cognito 用の6桁コードを生成する。"""
    assert totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59) == "287082"


def test_portal_origin() -> None:
    """スタック出力の HTTPS 配信元を受け付け、別ホストやパスを含む設定を拒否する。"""
    origin = "https://dexample.cloudfront.net"
    assert portal_origin(origin + "/") == origin
    for url in (origin + ".example.org", origin + "/login", origin.replace("https:", "http:")):
        with pytest.raises(ValueError, match="PortalUrl"):
            portal_origin(url)


def test_gateway_origin() -> None:
    """Bearerの送信先にはHTTPSのAPI Gateway標準エンドポイントだけを受け付ける。"""
    origin = "https://example123.execute-api.ap-northeast-1.amazonaws.com"
    assert gateway_origin(origin + "/") == origin
    for url in (
        "",
        origin + ".example.org",
        origin + "/path",
        origin + "?q",
        origin.replace("https:", "http:"),
    ):
        with pytest.raises(ValueError, match="GatewayEndpoint"):
            gateway_origin(url)


def test_only_expected_consumer() -> None:
    """専用ユーザーの識別子と一般利用者権限がすべて一致した場合に確認を通過する。"""
    profile = {
        "subject": "dedicated",
        "admin": False,
        "auditor": False,
        "projects": ["team"],
        "owners": ["team"],
        "leads": [],
    }
    assert is_test_consumer(profile, "dedicated")
    assert not is_test_consumer(profile, "other")
    for key, value in (("admin", True), ("auditor", True), ("owners", ["p"]), ("leads", ["p"])):
        assert not is_test_consumer({**profile, key: value}, "dedicated")


def test_deployed_scoped_write_status_matches_configuration() -> None:
    """通常版と固定版の保存可否を区別し、真偽値の取り違えや欠落を拒否する。"""
    floors = {
        "backend": {"version": 8, "commit": "a" * 40},
        "api-auth": {"version": 6, "commit": "b" * 40},
    }
    field = "scoped_write_available"
    for floor_config, expected in (({}, False), (floors, True)):
        for pin in ({}, {"api-auth": 6}):
            assert verify_scoped_write_status({field: expected}, floor_config, pin) == (
                "有効" if expected else "無効"
            )
            for wrong in (not expected, 0, 1, "true", "false", None):
                with pytest.raises(AssertionError, match="通常版"):
                    verify_scoped_write_status({field: wrong}, floor_config, pin)
            with pytest.raises(AssertionError, match="通常版"):
                verify_scoped_write_status({}, floor_config, pin)
    assert verify_scoped_write_status({}, {}, {"backend": 7}) == "固定版：旧応答項目なし"
    assert verify_scoped_write_status({field: False}, {}, {"backend": 8}) == "固定版：無効"
    for wrong in (True, 0, "false", None):
        with pytest.raises(AssertionError, match="未有効化"):
            verify_scoped_write_status({field: wrong}, {}, {"backend": 7})
    for version in (8, 9):
        for value in (False, True):
            assert verify_scoped_write_status({field: value}, floors, {"backend": version}) == (
                "固定版：可否確認のみ（有効化の証明対象外）"
            )
    for profile in ({}, {field: None}, {field: 1}, {field: "true"}):
        with pytest.raises(AssertionError, match="真偽値"):
            verify_scoped_write_status(profile, floors, {"backend": 8})
    for name, version in (("backend", 7), ("api-auth", 5)):
        with pytest.raises(ValueError, match="切り戻し"):
            verify_scoped_write_status({field: True}, floors, {name: version})
    for invalid_pin in ({"backend": True}, {"backend": "8"}, {"backend": 8, "api-auth": 6}):
        with pytest.raises(ValueError, match="切戻し設定"):
            verify_scoped_write_status({field: True}, floors, invalid_pin)
    with pytest.raises(ValueError, match="両方が必要"):
        verify_scoped_write_status({field: True}, {"backend": floors["backend"]}, {})


def test_deployed_failure_reports_only_source_location(tmp_path, monkeypatch):
    """認証後試験の失敗で本文やローカル変数を出力せず、失敗した検査の行を識別できる。"""
    import json
    import subprocess
    import sys
    from pathlib import Path

    from tests.e2e.deployed import conftest

    (tmp_path / "conftest.py").write_text(Path(conftest.__file__).read_text())
    (tmp_path / "probe_helper.py").write_text(
        'def fail():\n    raise ValueError("private-fixture-data")\n'
    )
    (tmp_path / "test_probe.py").write_text(
        "def test_probe(signed_in_consumer):\n    from probe_helper import fail; fail()\n"
        "\ndef test_ok():\n    pass\n"
        "\nimport pytest\n"
        "\nclass Page:\n    def locator(self, tag):\n        assert tag in ('main','nav','form','table')\n"
        "        return self\n"
        "    def count(self):\n        return 1\n"
        "\n@pytest.fixture\ndef signed_in_consumer():\n    return Page(), None\n"
    )
    diagnostics = tmp_path / "diagnostics.jsonl"
    monkeypatch.setenv("TSUGITE_DEPLOYED_DIAGNOSTICS", str(diagnostics))
    monkeypatch.setenv("GITHUB_RUN_ID", "1234")
    monkeypatch.setenv("GITHUB_SHA", "abc123")
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-rN", "--tb=no", "--show-capture=no"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 1
    assert "test_probe / call / test_probe.py:2" in run.stdout
    assert "private-fixture-data" not in run.stdout + run.stderr
    assert diagnostics.is_file()
    raw = diagnostics.read_text(encoding="utf-8")
    assert "private-fixture-data" not in raw
    records = [json.loads(line) for line in raw.splitlines()]
    cases = {row["case"]: row for row in records if row["phase"] == "call"}
    assert cases["test_probe.py::test_probe"]["outcome"] == "failed"
    assert cases["test_probe.py::test_probe"]["line"] == 2
    assert cases["test_probe.py::test_probe"]["exception_type"] == "ValueError"
    assert cases["test_probe.py::test_probe"]["frames"] == [
        {"file": "test_probe.py", "line": 2},
        {"file": "probe_helper.py", "line": 2},
    ]
    assert cases["test_probe.py::test_probe"]["screen_elements"] == {
        "main": 1,
        "nav": 1,
        "form": 1,
        "table": 1,
    }
    assert cases["test_probe.py::test_ok"]["frames"] == []
    assert cases["test_probe.py::test_ok"]["screen_elements"] is None
    assert cases["test_probe.py::test_ok"]["outcome"] == "passed"
    assert all(row["run_id"] == "1234" and row["sha"] == "abc123" for row in records)
