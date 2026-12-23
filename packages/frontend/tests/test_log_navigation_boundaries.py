"""監査一覧の閲覧可否・失敗・リンク操作で誤った遷移を防ぐことを検証する。"""

from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest
from test_access_log_detail import ROW
from test_components import render
from test_required_people_support import content


def test_audit_log_list_discriminates_denied_missing_empty_and_result(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """監査権限のない利用者には過去の一覧を表示せず、空と失敗を区別する。"""
    screen = portal_module("components.logs")
    ctx = screen.ctx
    monkeypatch.setattr(screen, "filters_view", lambda *_args, **_kwargs: None)
    ctx.update(me={"subject": "consumer", "admin": False, "auditor": False}, log_rows=[ROW])
    denied = content(render(screen.logs_view, "audit")[1])
    assert "閲覧する権限がありません" in denied and str(ROW["request_id"]) not in denied
    ctx["me"] = {"subject": "auditor", "admin": False, "auditor": True}
    ctx.pop("log_rows")
    missing = render(screen.logs_view, "audit")[1]
    assert "取得できませんでした" in content(missing)
    assert "data-list-retry-pending" not in missing.toxml()
    ctx["audit_list_retry_pending"] = True
    failed = render(screen.logs_view, "audit")[1]
    assert 'data-list-retry-pending="true"' in failed.toxml()
    ctx.update(log_rows=[], log_offset=20)
    empty = content(render(screen.logs_view, "audit")[1])
    assert "条件に一致するアクセスログはありません" in empty and "前へ" in empty
    success = {**ROW, "status": 200, "request_id": "second"}
    ctx.update(log_rows=[ROW, success], log_offset=0)
    dom = render(screen.logs_view, "audit")[1]
    text = content(dom)
    assert "呼び出し主体" in text and "利用プロジェクト" in text
    assert text.count("業務操作履歴で照合") == 2
    assert "http-success" in dom.toxml() and "http-failure" in dom.toxml()
    assert "audit-logs/" in dom.toxml() and str(ROW["request_id"]) in text


def test_audit_row_and_modified_link_are_independent(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """リンクそのものや別タブの操作では親行の選択を追加しない。"""
    screen = portal_module("components.logs")
    select, navigate = Mock(), Mock()
    monkeypatch.setattr(screen, "audit_selection", select)
    monkeypatch.setattr(screen, "action", navigate)
    normal = SimpleNamespace(ctrlKey=False, metaKey=False, shiftKey=False, altKey=False, target=Mock())
    path = "audit-logs/synthetic-id"
    screen.select_audit_link(path, normal)
    select.assert_called_once_with(path)
    for key in ("ctrlKey", "metaKey", "shiftKey", "altKey"):
        event = SimpleNamespace(**{**vars(normal), key: True})
        screen.select_audit_link(path, event)
    assert select.call_count == 1
    normal.target.closest.return_value = object()
    screen.follow_row(path, normal)
    navigate.assert_not_called()
    normal.target.closest.return_value = None
    screen.follow_row(path, normal)
    navigate.assert_called_once_with(screen.go, path)
    assert select.call_count == 2
    screen.follow_row("logs/personal-id", normal)
    assert select.call_count == 2 and navigate.call_count == 2
