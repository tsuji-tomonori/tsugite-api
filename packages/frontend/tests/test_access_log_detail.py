"""ログ一件の表示とページ移動を検証する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock

import pytest
from puepy import Page

ROW = {
    "at": "2026-11-23T09:57:09.010+00:00",
    "started_at": None,
    "responded_at": None,
    "duration_ms": 357,
    "status": 429,
    "error_code": "rate_limited",
    "request_id": "id+/=",
    "method": "GET",
    "operation": "/items",
    "actor": "consumer",
    "owner": "supply",
    "project": "finance",
    "asset_id": "inventory",
    "environment": "sandbox",
    "key_id": None,
}


def test_detail_timestamps_and_answers(portal_module: Callable[[str], ModuleType]) -> None:
    """過去分の推定時刻と実測時刻を区別し、質問には選んだ記録の結果と識別子で答える。"""
    display = portal_module("content.access_log_display")
    fields = dict(display.detail_fields(ROW))
    assert fields["呼び出し開始"].endswith("2026-11-23 09:57:08.653 UTC）（推定）")
    assert fields["応答"].endswith("09.010 UTC）（記録時刻から推定）")
    assert fields["処理時間"] == "357 ms" and fields["キーID"] == "なし"
    assert "rate_limited" in display.answer_log_question(ROW, "エラーの原因は？")
    assert "357 ms" in display.answer_log_question(ROW, "何秒？")
    assert "consumer" in display.answer_log_question(ROW, "誰が呼んだ？")
    assert display.answer_log_question(ROW, "明日の天気を教えて") is None
    assert "処理時間" in display.answer_log_question(ROW, "概要を教えて")
    measured = {**ROW, "status": 200, "started_at": ROW["at"], "responded_at": ROW["at"]}
    assert "推定" not in str(display.timing(measured))
    assert "エラーコード" not in dict(display.detail_fields(measured))


def test_log_limit_kind_only_on_personal_429(portal_module: Callable[[str], ModuleType]) -> None:
    """本人ログの429だけに判明した制限の種別を表示し、古い429を推定しない。"""
    display = portal_module("content.access_log_display")
    for code, label in (
        ("project_period_limit", "プロジェクト別の期間上限"),
        ("product_environment_shared_limit", "商品・環境の共有送信枠"),
        ("http_429", "記録なし"),
        (None, "記録なし"),
    ):
        row = {**ROW, "status": 429, "error_code": code}
        assert dict(display.detail_fields(row, show_limit=True))["制限の種類"] == label
        assert "制限の種類" not in dict(display.detail_fields(row))
    assert "制限の種類" not in dict(
        display.detail_fields({**ROW, "status": 403, "error_code": "http_403"}, show_limit=True)
    )


def test_detail_link_preserves_scope_and_id(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """共有用URLから記号を含む元のIDと閲覧範囲を復元し、1件だけを読み込む。"""
    logs = portal_module("actions.logs")
    api = AsyncMock(return_value=ROW)
    monkeypatch.setattr(portal_module("apis.client"), "api", api)
    page = logs.detail_path("id+/=", "team", "chat", audit=True)
    monkeypatch.setattr(logs, "route", lambda: page)
    asyncio.run(logs.load_detail(page))
    api.assert_awaited_once_with("/access-logs/detail?request_id=id%2B%2F%3D&unit=team&scope=audit")
    assert logs.ctx["log_detail"] == (page, ROW, "team", "chat")


def test_log_page_shows_only_requested_rows(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """次ページ確認用の21件目を表に出さず、最終ページで次への案内を消す。"""
    from unittest.mock import patch
    from xml.dom.minidom import Document

    from puepy.core import Tag

    logs = portal_module("components.logs")
    monkeypatch.setattr(logs, "filters_view", lambda _, **kwargs: None)
    logs.ctx["log_rows"] = [{**ROW, "request_id": f"id-{n}"} for n in range(21)]

    class ListPage(Page):
        def populate(self) -> None:
            logs.logs_view()

    def table_page() -> Any:
        page = ListPage()
        with page:
            page.generate_children()
        with patch.object(Tag, "document", Document()):
            return page.render()

    dom = table_page()
    assert len(dom.getElementsByTagName("tr")) == 21
    assert "id-20" not in dom.toxml() and "次へ" in dom.toxml()
    logs.ctx.update(log_offset=20, log_rows=[{**ROW, "request_id": "id-20"}])
    xml = table_page().toxml()
    assert "21～21件" in xml and "次へ" not in xml and "前へ" in xml


def test_paging_back_keeps_the_time_window(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """前のページに戻る間に新しい呼び出しがあっても、検索期間を固定して同じ行を表示する。"""
    from unittest.mock import Mock
    from urllib.parse import parse_qs, urlsplit

    logs = portal_module("actions.logs")
    monkeypatch.setattr(logs, "load_dimensions", AsyncMock())
    monkeypatch.setattr(portal_module("apis.client"), "api", AsyncMock(return_value=[]))
    periods = Mock(side_effect=[{"end": "first"}, {"end": "refreshed"}])
    monkeypatch.setattr(logs, "time_params", periods)
    asyncio.run(logs.load_logs("logs"))
    asyncio.run(logs.log_page(20))
    asyncio.run(logs.log_page(0))
    asyncio.run(logs.load_logs("logs"))
    queries = [
        parse_qs(urlsplit(call.args[0]).query)
        for call in portal_module("apis.client").api.await_args_list
    ]
    assert [(q["offset"][0], q["end"][0]) for q in queries] == [
        ("0", "first"),
        ("20", "first"),
        ("0", "first"),
        ("0", "refreshed"),
    ]


@pytest.mark.parametrize(
    ("role", "owner", "select", "visible_entry", "paired"),
    [
        pytest.param(
            "auditor",
            "viewer",
            True,
            True,
            True,
            id="auditor",
            marks=pytest.mark.case_detail("監査担当の取得済みページの選択を保つ。"),
        ),
        pytest.param(
            "admin",
            "viewer",
            True,
            True,
            True,
            id="admin",
            marks=pytest.mark.case_detail("管理者の取得済みページの選択を保つ。"),
        ),
        pytest.param(
            "leader",
            "viewer",
            True,
            True,
            False,
            id="leader",
            marks=pytest.mark.case_detail("担当リーダーは元の詳細だけを表示する。"),
        ),
        pytest.param(
            "auditor",
            "other",
            True,
            True,
            False,
            id="other-viewer",
            marks=pytest.mark.case_detail("別の利用者が取得したページを使わない。"),
        ),
        pytest.param(
            "auditor",
            "viewer",
            False,
            True,
            False,
            id="direct",
            marks=pytest.mark.case_detail("一覧を選ばない直URLでは詳細だけを読み込む。"),
        ),
        pytest.param(
            "auditor",
            "viewer",
            True,
            False,
            False,
            id="off-page",
            marks=pytest.mark.case_detail("選択が今のページになければ左側に一覧を出さない。"),
        ),
    ],
)
def test_audit_pair_uses_only_the_selected_page(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    role: str,
    owner: str,
    select: bool,
    visible_entry: bool,
    paired: bool,
) -> None:
    """同じ全体監査の利用者が取得済みページから選んだ場合にだけ詳細と一覧を組み合わせる。"""
    logs = portal_module("actions.logs")
    detail = AsyncMock(return_value=ROW)
    monkeypatch.setattr(logs.activity_api, "log_detail", detail)
    page = logs.detail_path(ROW["request_id"], "team", audit=True)
    monkeypatch.setattr(logs, "route", lambda: page)
    logs.ctx.update(
        me={"subject": "viewer", **({"leads": ["team"]} if role == "leader" else {role: True})},
        audit_list_viewer=owner,
        log_period={"scope": "audit", "unit": "team"},
        log_rows=[ROW if visible_entry else {**ROW, "request_id": "other-request"}],
    )
    if select:
        logs.audit_selection(page)
    asyncio.run(logs.load_detail(page))
    detail.assert_awaited_once_with(ROW["request_id"], "team", "audit")
    assert logs.ctx["log_detail"][:2] == (page, ROW)
    assert logs.audit_pair_rows(page) == ([ROW] if paired else [])
    assert "audit_pair_target" not in logs.ctx


def test_audit_pair_ignores_old_detail_and_replaced_list(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """古い詳細の応答で選択を上書きせず、新しい検索結果を別の詳細に混ぜない。"""
    logs = portal_module("actions.logs")
    first = ROW["request_id"]
    second = "other-authorized-request"
    paths = {key: logs.detail_path(key, audit=True) for key in (first, second)}
    location = paths[first]
    monkeypatch.setattr(logs, "route", lambda: location)
    logs.ctx.update(
        me={"subject": "viewer", "auditor": True},
        audit_list_viewer="viewer",
        log_period={"scope": "audit"},
        log_rows=[ROW, {**ROW, "request_id": second}],
    )

    async def visit() -> None:
        nonlocal location
        started, release = asyncio.Event(), asyncio.Event()
        calls = []

        async def log_detail(key: str, unit: str, scope: str) -> dict[str, Any]:
            calls.append((key, unit, scope))
            if len(calls) == 1:
                started.set()
                await release.wait()
                return {**ROW, "request_id": key, "duration_ms": 1}
            return {**ROW, "request_id": key, "duration_ms": 99}

        monkeypatch.setattr(logs.activity_api, "log_detail", log_detail)
        logs.audit_selection(location)
        old = asyncio.create_task(logs.load_detail(location))
        await started.wait()
        for key in (second, first):
            location = paths[key]
            logs.audit_selection(location)
            await logs.load_detail(location)
            assert logs.ctx["log_detail"][1]["request_id"] == key
            assert [row["request_id"] for row in logs.audit_pair_rows(location)] == [first, second]
        release.set()
        await old
        assert calls == [(key, "", "audit") for key in (first, second, first)]
        assert logs.ctx["log_detail"][1]["duration_ms"] == 99
        logs.ctx["log_rows"] = [{**ROW, "request_id": second}]
        assert logs.audit_pair_rows(location) == []
        assert logs.ctx["log_detail"][1]["request_id"] == first

    asyncio.run(visit())


def test_audit_detail_displays_only_recorded_provenance(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """監査詳細に実行当時の版と根拠だけを示し、未記録・自動承認・本人詳細を区別する。"""
    from unittest.mock import patch
    from xml.dom.minidom import Document

    from puepy.core import Tag

    logs = portal_module("components.logs")
    logs.ctx["me"] = {"subject": "auditor", "admin": False, "auditor": True}

    def render(row: dict[str, Any], *, audit: bool) -> str:
        class DetailPage(Page):
            def populate(self) -> None:
                logs.log_detail_body(row, "finance", audit=audit)

        page = DetailPage()
        with page:
            page.generate_children()
        with patch.object(Tag, "document", Document()):
            return str(page.render().toxml())

    manual = {
        **ROW,
        "spec_release_number": 4,
        "approval_basis": "manual",
        "approval_request_id": "decision-id",
    }
    known = render(manual, audit=True)
    assert "実行時の公開版" in known and ">4<" in known and "人による承認" in known
    assert "承認の業務操作履歴を開く" in known and "decision-id" in known
    assert "決定者" not in known
    private = render(manual, audit=False)
    assert "実行時の公開版" not in private and "decision-id" not in private
    automatic = render({**ROW, "approval_basis": "automatic"}, audit=True)
    assert "自動承認" in automatic and "承認の業務操作履歴を開く" not in automatic
    missing = render(ROW, audit=True)
    assert missing.count("未記録") == 2 and "承認の業務操作履歴を開く" not in missing
