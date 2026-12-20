"""アクセスログのダウンロードを検証する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest


def test_failed_log_download_reports_error(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """ログ取得に失敗したときも認証ヘッダーを送り、ダウンロードを中止して理由を表示する。"""
    logs = portal_module("actions.logs")
    monkeypatch.setattr(logs.window, "Array", Mock(), raising=False)
    monkeypatch.setattr(
        portal_module("apis.client"), "store", Mock(getItem=Mock(return_value="test-token"))
    )
    monkeypatch.setattr(logs.window, "location", SimpleNamespace(hash="#/logs"), raising=False)
    logs.ctx["log_period"] = {"scope": "personal"}
    fetch = AsyncMock(return_value=SimpleNamespace(ok=False))
    monkeypatch.setattr(portal_module("apis.activity"), "fetch", fetch)
    save = Mock()
    monkeypatch.setattr(logs, "save_blob", save)

    monkeypatch.setattr(logs.window, "console", Mock(), raising=False)
    with pytest.raises(ValueError, match="ログを取得できませんでした") as error:
        asyncio.run(logs.download_logs())
    assert fetch.await_args is not None
    assert fetch.await_args.kwargs["headers"]["Authorization"] == "Bearer test-token"
    portal_module("apis.client").report(error.value, "download_logs")
    logs.window.console.error.assert_called_once()
    save.assert_not_called()


@pytest.mark.parametrize(
    "allowed",
    [
        pytest.param(
            True,
            id="complete",
            marks=pytest.mark.case_detail("取得できた2ページの実ファイル3行を数える。"),
        ),
        pytest.param(
            False,
            id="interrupted",
            marks=pytest.mark.case_detail("2ページ目の失敗で保存と以前の通知を出さない。"),
        ),
    ],
)
def test_audit_download_counts_only_handed_off_file(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, allowed: bool
) -> None:
    """監査ログの全ページが揃ったときだけ、渡したファイルの正しい件数を通知する。"""
    logs = portal_module("actions.logs")
    logs.ctx.update(
        me={"subject": "audit", "auditor": True},
        log_period={"scope": "audit"},
        access_id="known",
    )
    logs.ctx["access_download_notice"] = logs.DownloadNotice(logs.log_export_selection(), "old", 42)
    save = Mock()
    parts = Mock()
    monkeypatch.setattr(logs, "save_blob", save)
    monkeypatch.setattr(logs.window, "Array", Mock(new=Mock(return_value=parts)), raising=False)
    monkeypatch.setattr(logs.window, "Blob", Mock(), raising=False)

    def response(data: str, next_cursor: str = "") -> SimpleNamespace:
        blob = SimpleNamespace(text=AsyncMock(return_value=data))
        return SimpleNamespace(
            ok=True,
            js_response=SimpleNamespace(
                headers={"x-next-cursor": next_cursor},
                blob=AsyncMock(return_value=blob),
            ),
        )

    first = response('{"status":200,"message":"改行は\\nと記録"}\n{"status":200}\n', "next")
    second = response('{"status":502}\n') if allowed else SimpleNamespace(ok=False)
    source = AsyncMock(side_effect=[first, second])
    monkeypatch.setattr(logs.activity_api, "download_chunk", source)
    if allowed:
        asyncio.run(logs.download_logs())
        assert parts.push.call_count == 2
        assert save.call_args.args[1] == "access-log.jsonl"
        reported = logs.ctx["access_download_notice"]
        assert (reported.filename, reported.row_count) == ("access-log.jsonl", 3)
        text = portal_module("runtime.portal_download").download_notice
        assert "3 件" in text(reported, logs.log_export_selection())
        logs.ctx["access_id"] = "another"
        assert not text(reported, logs.log_export_selection())
        logs.ctx["access_id"] = "known"
        logs.ctx["me"] = {"subject": "audit", "auditor": False}
        assert not text(reported, logs.log_export_selection())
    else:
        with pytest.raises(ValueError, match="ログを取得できませんでした"):
            asyncio.run(logs.download_logs())
        save.assert_not_called()
        assert "access_download_notice" not in logs.ctx
