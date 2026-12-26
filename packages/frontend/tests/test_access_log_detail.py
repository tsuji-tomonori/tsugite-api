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
        "spec_api_version": "1.0.0",
        "approval_basis": "manual",
        "approval_request_id": "decision-id",
    }
    known = render(manual, audit=True)
    assert "実行時の公開版" in known and ">4<" in known and "人による承認" in known
    assert "実行時のOpenAPI仕様バージョン" in known and ">1.0.0<" in known
    assert "承認の業務操作履歴を開く" in known and "decision-id" in known
    assert "決定者" not in known
    private = render(manual, audit=False)
    assert "実行時の公開版" not in private and "decision-id" not in private
    assert "実行時のOpenAPI仕様バージョン" not in private and "1.0.0" not in private
    automatic = render({**ROW, "approval_basis": "automatic"}, audit=True)
    assert "自動承認" in automatic and "承認の業務操作履歴を開く" not in automatic
    missing = render(ROW, audit=True)
    assert missing.count("未記録") == 3 and "承認の業務操作履歴を開く" not in missing


@pytest.mark.parametrize(
    "invalid",
    (
        pytest.param("logout", marks=pytest.mark.case_detail("ログアウトした場合は再取得しない。")),
        pytest.param("role", marks=pytest.mark.case_detail("監査権限が失われた場合は再取得しない。")),
        pytest.param(
            "subject", marks=pytest.mark.case_detail("閲覧者が切り替わった場合は再取得しない。")
        ),
        pytest.param("unknown", marks=pytest.mark.case_detail("履歴にない実行IDを渡さない。")),
        pytest.param("mixed", marks=pytest.mark.case_detail("別の実行IDが混ざった応答は拒否する。")),
        pytest.param(
            "error", marks=pytest.mark.case_detail("再取得に失敗した場合は古い一覧を表示しない。")
        ),
        pytest.param("valid", marks=pytest.mark.case_detail("元の期間と同じ実行IDで再取得する。")),
    ),
)
def test_audit_return_requires_same_reader_and_exact_results(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, invalid: str
) -> None:
    """元の権限と期間の再取得だけを許し、異なる結果や失敗を表示しない。"""
    logs = portal_module("actions.logs")
    trace = str(ROW["request_id"])
    reader = {"subject": "auditor-one", "auditor": True, "projects": ["finance"]}
    period = {"scope": "audit", "from": "2026-12-18", "to": "2026-12-19", "unit": "finance"}
    filters = {"unit": "finance"}
    logs.ctx.update(
        me=reader,
        audit_list_viewer="auditor-one",
        log_period=period,
        filters=filters,
        log_rows=[ROW],
        audit_id=trace,
        rows=[ROW],
    )
    monkeypatch.setattr(logs, "route", lambda: "audit-logs/" + trace)
    logs.remember_audit_return(trace)
    monkeypatch.setattr(logs, "route", lambda: "audit")
    entry = logs.audit_return_selection()
    assert entry is not None
    if invalid == "logout":
        logs.ctx["me"] = None
    elif invalid == "role":
        logs.ctx["me"] = {**reader, "auditor": False}
    elif invalid == "subject":
        logs.ctx["me"] = {**reader, "subject": "auditor-two"}
    elif invalid == "unknown":
        logs.ctx["rows"] = [{"request_id": "different"}]
        assert logs.audit_return_selection() is None
        return
    monkeypatch.setattr(logs, "route", lambda: "audit-logs")
    api = AsyncMock(return_value=[ROW])
    if invalid == "mixed":
        api.return_value = [ROW, {**ROW, "request_id": "different"}]
    if invalid == "error":
        api.side_effect = ValueError("unavailable")
    monkeypatch.setattr(logs.activity_api, "logs", api)
    if invalid in ("mixed", "error"):
        with pytest.raises(ValueError, match="照合したID|unavailable"):
            asyncio.run(logs.fetch_audit_return(entry, "audit-logs"))
    else:
        asyncio.run(logs.fetch_audit_return(entry, "audit-logs"))
    if invalid in ("logout", "role", "subject"):
        api.assert_not_awaited()
    if invalid == "valid":
        api.assert_awaited_once_with(
            {**period, "request_id": trace, "offset": 0, "limit": 21, "numbered": "true"}
        )
        assert logs.ctx["log_rows"] == [ROW]
    else:
        assert "log_rows" not in logs.ctx


@pytest.mark.parametrize(
    "change",
    (
        pytest.param("id", marks=pytest.mark.case_detail("新しい検索IDの結果を保持する。")),
        pytest.param("period", marks=pytest.mark.case_detail("新しい期間の結果を保持する。")),
        pytest.param("filters", marks=pytest.mark.case_detail("新しい絞り込みの結果を保持する。")),
        pytest.param("back", marks=pytest.mark.case_detail("画面を離れて戻った後の結果を保持する。")),
        pytest.param(
            "login", marks=pytest.mark.case_detail("同じ利用者で再ログインした結果を保持する。")
        ),
        pytest.param("second", marks=pytest.mark.case_detail("後から開始した照合結果を保持する。")),
        pytest.param("error", marks=pytest.mark.case_detail("期限切れの通信失敗を新画面に出さない。")),
        pytest.param("empty", marks=pytest.mark.case_detail("同じIDの再取得が0件なら空の結果を出す。")),
    ),
)
def test_audit_return_ignores_a_superseded_response(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    """古い成功・失敗が、別条件や後発の照合を上書きしない。"""
    logs = portal_module("actions.logs")
    trace = str(ROW["request_id"])
    me = {"subject": "auditor-one", "auditor": True, "projects": ["finance"]}
    period = {"scope": "audit", "start": "2026-12-18", "end": "2026-12-19", "unit": "finance"}
    filters = {"unit": "finance", "env": "sandbox"}
    new_row = {**ROW, "request_id": "new"}
    logs.ctx.update(
        me=me, filters=filters.copy(), log_period=period.copy(), navigation_read_generation=object()
    )
    monkeypatch.setattr(logs, "route", lambda: "audit-logs")
    entry = logs.AuditReturn(logs.audit_reader(me), trace, period, filters)

    async def late(_: dict[str, Any]) -> list[dict[str, Any]]:
        if change == "empty":
            return []
        if change == "id":
            logs.ctx["access_id"] = "new"
        elif change == "period":
            logs.ctx["log_period"]["end"] = "2026-12-20"
        elif change == "filters":
            logs.ctx["filters"]["env"] = "production"
        elif change in ("back", "error"):
            logs.ctx["navigation_read_generation"] = object()
        elif change == "login":
            logs.ctx.clear()
            logs.ctx.update(me=me, access_id=trace, log_offset=0, filters=filters, log_period=period)
        elif change == "second":

            async def current(_: dict[str, Any]) -> list[dict[str, Any]]:
                return [new_row]

            monkeypatch.setattr(logs.activity_api, "logs", current)
            await logs.fetch_audit_return(entry._replace(trace="new"), "audit-logs")
            return [ROW]
        logs.ctx["log_rows"] = [new_row]
        if change == "error":
            raise ValueError("obsolete network failure")
        return [ROW]

    monkeypatch.setattr(logs.activity_api, "logs", late)
    asyncio.run(logs.fetch_audit_return(entry, "audit-logs"))
    assert logs.ctx["log_rows"] == ([] if change == "empty" else [new_row])


@pytest.mark.parametrize(
    "case",
    (
        pytest.param("workspace", marks=pytest.mark.case_detail("旧組織応答から候補を要求しない。")),
        pytest.param("dimensions", marks=pytest.mark.case_detail("旧候補応答を画面へ渡さない。")),
        pytest.param("error", marks=pytest.mark.case_detail("旧取得の失敗を新画面へ出さない。")),
        pytest.param("active-error", marks=pytest.mark.case_detail("現在の取得失敗を隠さない。")),
        pytest.param("scope", marks=pytest.mark.case_detail("消えた所属の候補を全件で代用しない。")),
        pytest.param("active", marks=pytest.mark.case_detail("同じ範囲の組織と候補だけを返す。")),
    ),
)
def test_audit_return_reads_dimensions_without_stale_commits(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """復帰中の中間応答はステージし、古い画面状態を復元しない。"""
    activity = portal_module("actions.activity")
    activity.ctx.update(me={"auditor": True}, workspace={"new": True}, dims=[{"new": True}])
    active = True
    candidate = {"leads": [], "units": [{"id": "finance", "kind": "project"}]}

    async def workspace() -> dict[str, Any]:
        nonlocal active
        if case == "workspace":
            active = False
        return {"leads": [], "units": []} if case == "scope" else candidate

    async def dimensions(_path: str, _params: dict[str, Any]) -> list[dict[str, Any]]:
        nonlocal active
        if case in {"dimensions", "error"}:
            active = False
        if case in {"error", "active-error"}:
            raise ValueError("network failure")
        return [{"candidate": True}]

    fetch = AsyncMock(side_effect=dimensions)
    monkeypatch.setattr(activity.organization_api, "workspace", workspace)
    monkeypatch.setattr(activity.activity_api, "dimensions", fetch)
    if case == "active-error":
        with pytest.raises(ValueError, match="network failure"):
            asyncio.run(activity.read_log_dimensions("audit", "finance", lambda: active))
    else:
        result = asyncio.run(activity.read_log_dimensions("audit", "finance", lambda: active))
        if case == "dimensions":
            assert result is None, "[audit-return-stale-dimensions] 古い候補は画面へ渡さない"
        else:
            assert result == ((candidate, [{"candidate": True}]) if case == "active" else None)
    if case in {"workspace", "scope"}:
        fetch.assert_not_awaited()
    else:
        fetch.assert_awaited_once_with("/access-logs/dimensions", {"unit": "finance", "scope": "audit"})
    assert activity.ctx["workspace"] == {"new": True}
    assert activity.ctx["dims"] == [{"new": True}]


def test_direct_personal_log_detail_uses_approved_labels(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """本人の直接リンクを開くと同じ所属の商品名を補い、再表示時は取得済みの候補を使う。"""
    logs = portal_module("actions.logs")
    logs.ctx["me"] = {"subject": "consumer", "projects": ["finance"]}
    page = logs.detail_path(ROW["request_id"])
    monkeypatch.setattr(logs, "route", lambda: page)
    monkeypatch.setattr(logs.activity_api, "log_detail", AsyncMock(return_value=ROW))
    names = logs.LoadedDimensions(
        {
            "my_units": ["finance"],
            "units": [{"id": "finance", "kind": "project", "name": "財務"}],
        },
        [
            {"asset_id": "inventory", "name": "倉庫在庫", "project": "finance"},
            {"asset_id": "inventory", "name": "別部署の商品", "project": "other"},
        ],
    )
    read = AsyncMock(return_value=names)
    monkeypatch.setattr(logs, "read_log_dimensions", read)
    for _ in range(2):
        asyncio.run(logs.load_named_detail(page))
        assert logs.inquiry_labels(ROW) == ("倉庫在庫", "財務")
    read.assert_awaited_once()
    assert read.await_args is not None and read.await_args.args[:2] == ("personal", "")
    logs.ctx["me"] = {"subject": "unknown"}
    assert logs.inquiry_labels(ROW) == ("未確認", "未確認")
    asyncio.run(logs.load_named_detail(page))
    read.assert_awaited_once()


def test_direct_audit_log_only_reuses_same_reader_and_unit(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """監査の所属と権限の両方が一致する場合にだけ、同じ記録へ表示名を添える。"""
    logs = portal_module("actions.logs")
    me = {"subject": "reader", "leads": ["finance"]}
    logs.ctx["me"] = me
    page = logs.detail_path(ROW["request_id"], "finance", audit=True)
    monkeypatch.setattr(logs, "route", lambda: page)
    monkeypatch.setattr(logs.activity_api, "log_detail", AsyncMock(return_value=ROW))
    names = logs.LoadedDimensions(
        {
            "users": [{"subject": "consumer", "full_name": "合成 利用者"}],
            "units": [{"id": "finance", "kind": "project", "name": "財務"}],
        },
        [{"asset_id": "inventory", "name": "倉庫在庫", "project": "finance"}],
    )
    read = AsyncMock(return_value=names)
    monkeypatch.setattr(logs, "read_log_dimensions", read)
    asyncio.run(logs.load_named_detail(page))
    assert read.await_args is not None and read.await_args.args[:2] == ("audit", "finance")
    assert logs.audit_names(ROW, "finance") == ("倉庫在庫", "財務", "合成 利用者")
    assert logs.audit_names(ROW, "other") == ("", "", ""), (
        "[audit-name-unit] 別の監査範囲で名称を再利用しない"
    )
    me["leads"] = ["other"]
    assert logs.audit_names(ROW, "finance") == ("", "", "")
    logs.ctx.pop("audit_log_labels")

    async def late(scope: str, unit: str, current: Callable[[], bool]) -> Any:
        assert current()
        logs.ctx["me"] = {"subject": "other-reader", "leads": ["finance"]}
        assert not current()
        return names

    me["leads"] = ["finance"]
    read.side_effect = late
    asyncio.run(logs.load_named_detail(page))
    assert "audit_log_labels" not in logs.ctx
