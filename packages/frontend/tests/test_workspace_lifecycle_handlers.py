"""組織の事前確認と確定のイベント境界を検証する。"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import render
from test_workspace_screens import directory, screen


@pytest.mark.parametrize(
    "transfer",
    [
        pytest.param(
            True,
            id="transfer",
            marks=pytest.mark.case_detail("移管先が一致した現在の確認だけ確定する。"),
        ),
        pytest.param(
            False, id="retirement", marks=pytest.mark.case_detail("現在の廃止確認だけ確定する。")
        ),
    ],
)
def test_lifecycle_requires_a_current_confirmed_dialog(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, transfer: bool
) -> None:
    """忙しい操作、取消、古い確認を無視し、同じ対象の確定でだけ更新する。"""
    data = directory()
    data["admin"] = True
    screen(portal_module, "projects/detail/p", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["admin"] = True
    ui.ctx["busy"] = False
    module = portal_module("components.workspace_lifecycle")
    operation = "transfer" if transfer else "retirement"
    prefix = "project-" + operation
    committed = AsyncMock()
    view = module.LifecyclePreview("p", {"p": "計画"}, [("other", "別のプロジェクト")])
    handlers: dict[str, Callable[[SimpleNamespace], None]] = {}
    raw_button: Callable[..., object] = module.t.button

    def button(*args: Any, **attrs: Any) -> object:
        if handler := attrs.get("on_click"):
            handlers[attrs.get("id", args[0])] = handler
        return raw_button(*args, **attrs)

    monkeypatch.setattr(module.t, "button", button, raising=False)
    modal = SimpleNamespace(open=False)
    modal.showModal = Mock(side_effect=lambda: setattr(modal, "open", True))
    modal.close = Mock(side_effect=lambda: setattr(modal, "open", False))
    panel = SimpleNamespace(hidden=False)
    nodes = {
        prefix + "-dialog": modal,
        prefix + "-open": SimpleNamespace(focus=Mock()),
        prefix + "-cancel": SimpleNamespace(focus=Mock()),
        "unit-lifecycle-result": panel,
    }
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=nodes.get))
    value = Mock(return_value="other")
    monkeypatch.setattr(module, "value", value)
    result: dict[str, Any] = {
        "source": "p",
        "destination": "other" if transfer else None,
        "impacts": {key: 0 for key, _ in module.IMPACTS},
        "projected_internal_member_count": 3,
        "source_member_count": 1,
        "blockers": [],
    }
    fetch = AsyncMock(return_value=result)
    monkeypatch.setattr(module.organization_api, "lifecycle_preview", fetch)

    async def run(handler: Callable[..., Awaitable[None]], *args: Any, **_kwargs: Any) -> None:
        await handler(*args)

    monkeypatch.setattr(module, "run", run)
    render(view.project_transfer if transfer else view.project_removal, committed)
    event = SimpleNamespace(preventDefault=Mock(), currentTarget=nodes[prefix + "-open"])
    start = handlers[prefix + "-open"]
    dismiss = handlers[prefix + "-cancel"]
    confirm = handlers["移管する" if transfer else "削除する"]

    async def exercise() -> None:
        ui.ctx["busy"] = True
        start(event)
        await asyncio.sleep(0)
        fetch.assert_not_awaited()
        dismiss(event)
        confirm(event)
        modal.close.assert_not_called()
        ui.ctx["busy"] = False
        confirm(event)
        await asyncio.sleep(0)
        committed.assert_not_awaited()
        start(event)
        await asyncio.sleep(0)
        assert panel.hidden and modal.open
        nodes[prefix + "-cancel"].focus.assert_called_once()
        dismiss(event)
        assert not modal.open
        committed.assert_not_awaited()

        # 別の画面で同じ組織を再読込した後に古いボタンを押しても操作は確定しない。
        start(event)
        await asyncio.sleep(0)
        assert modal.open
        ui.ctx["workspace"] = {**data}
        confirm(event)
        await asyncio.sleep(0)
        committed.assert_not_awaited()
        assert not modal.open
        ui.ctx["workspace"] = data

        start(event)
        await asyncio.sleep(0)
        committed.assert_not_awaited()
        assert modal.open
        confirm(event)
        await asyncio.sleep(0)
        committed.assert_awaited_once_with(*(("other",) if transfer else ()))
        assert not modal.open
        assert fetch.await_count == 3

    asyncio.run(exercise())
    if transfer:
        _, dom = render(view.project_transfer, committed)
        assert "移管後の有効な直接所属の見込み（内部記録）：3人" in dom.toxml()
        assert "移管先：別のプロジェクト（other）" in dom.toxml()


def test_lifecycle_selection_change_and_failed_fetch_are_not_confirmation(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """不正な移管先では取得せず、取得不可と正常なゼロを同じにしない。"""
    data = directory()
    data["admin"] = True
    screen(portal_module, "projects/detail/p", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["admin"] = True
    module = portal_module("components.workspace_lifecycle")
    panel = SimpleNamespace(hidden=False)
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=lambda _id: panel))
    get_value = Mock(return_value="invalid")
    monkeypatch.setattr(module, "value", get_value)
    view = module.LifecyclePreview("p", {"p": "計画"}, [("other", "別のプロジェクト")])
    fetch = AsyncMock()
    monkeypatch.setattr(module.organization_api, "lifecycle_preview", fetch)
    with pytest.raises(module.client.InputError, match="移管先を選択"):
        asyncio.run(view.inspect(True))
    fetch.assert_not_awaited()
    view.change(SimpleNamespace(target=SimpleNamespace(value="other")))
    assert panel.hidden and view.destination == "other"
    get_value.return_value = "other"
    fetch.return_value = {"source": "other", "destination": "p", "impacts": {}, "blockers": []}
    asyncio.run(view.inspect(True))
    assert view.state["result"] is None
    assert "影響を取得できませんでした" in render(view.controls)[1].toxml()
    asyncio.run(view.close())
    assert ui.ctx["workspace_lifecycle"]["selection"] == "other"
    assert "result" not in ui.ctx["workspace_lifecycle"]


def test_workspace_rejects_late_records_of_previous_page_and_viewer(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """遅れて到着した組織情報・商品数・監視情報を新しい表示へ持ち越さない。"""
    data = directory()
    data["my_units"] = ["p"]
    data["leads"] = ["p"]
    ui = portal_module("runtime.portal_ui")
    module = portal_module("actions.workspace")

    async def late(which: str) -> None:
        chosen = "projects/monitor/p" if which == "usage" else "projects"
        screen(portal_module, chosen, data)
        ui.ctx["me"]["projects"] = ["p"]
        started, release = asyncio.Event(), asyncio.Event()

        async def delayed(*_args: object) -> dict[str, Any]:
            started.set()
            await release.wait()
            return {"active_product_count": 9} if which == "count" else data

        monkeypatch.setattr(
            module.organization_api,
            "workspace",
            delayed if which == "directory" else AsyncMock(return_value=data),
        )
        monkeypatch.setattr(module.activity_api, "active_access_right_count", delayed)
        monkeypatch.setattr(module.organization_api, "unit_usage", delayed)
        first = asyncio.create_task(module.load_workspace(chosen))
        await started.wait()
        ui.ctx["me"]["subject"] = "new-viewer"
        release.set()
        await first
        assert "workspace_product_counts" not in ui.ctx and "workspace_usage" not in ui.ctx
        if which == "directory":
            assert "workspace" not in ui.ctx

    for stage in ("directory", "count", "usage"):
        asyncio.run(late(stage))


def test_workspace_treats_project_count_failure_as_unknown_and_propagates_expired_session(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """取得失敗は0件に置換せず、セッション切れは通常の認証処理に渡す。"""
    data = directory()
    data["my_units"] = ["p"]
    page = screen(portal_module, "projects", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["projects"] = ["p"]
    workspace = portal_module("actions.workspace")
    monkeypatch.setattr(workspace.organization_api, "workspace", AsyncMock(return_value=data))
    count = AsyncMock(side_effect=workspace.client.ResponseError(status=503))
    monkeypatch.setattr(workspace.activity_api, "active_access_right_count", count)
    asyncio.run(workspace.load_workspace("projects"))
    assert ui.ctx["workspace_product_counts"][2] == {"p": None}
    assert "未確認" in render(page.view)[1].toxml()
    count.side_effect = workspace.client.ResponseError(status=401)
    with pytest.raises(workspace.client.ResponseError) as failure:
        asyncio.run(workspace.load_workspace("projects"))
    assert failure.value.status == 401
    assert "workspace_product_counts" not in ui.ctx


def test_workspace_admin_summaries_and_leader_metrics_fail_independently(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """付加集計だけ失敗しても元の一覧を維持し、期限切れと区別する。"""
    data = directory()
    data["admin"] = True
    module = portal_module("actions.workspace")
    ui = portal_module("runtime.portal_ui")
    org = module.organization_api
    monkeypatch.setattr(org, "workspace", AsyncMock(return_value=data))
    counts = AsyncMock()
    monkeypatch.setattr(org, "unit_summaries", counts)
    screen(portal_module, "departments", data)
    ui.ctx["me"]["admin"] = True
    for status in (503, 401):
        counts.side_effect = module.client.ResponseError(status=status)
        if status == 401:
            with pytest.raises(module.client.ResponseError):
                asyncio.run(module.load_workspace("departments"))
        else:
            asyncio.run(module.load_workspace("departments"))
        assert ui.ctx["workspace"] is data and "workspace_summaries" not in ui.ctx
    data["units"] = []
    counts.reset_mock()
    asyncio.run(module.load_workspace("departments"))
    counts.assert_not_awaited()

    data.update(directory())
    screen(portal_module, "departments/monitor/d00", data)
    usage = {"calls": 1}
    monkeypatch.setattr(org, "unit_usage", AsyncMock(return_value=usage))
    metrics = AsyncMock(side_effect=module.client.ResponseError(status=401))
    monkeypatch.setattr(module.activity_api, "metrics", metrics)
    with pytest.raises(module.client.ResponseError):
        asyncio.run(module.load_workspace("departments/monitor/d00"))
    assert ui.ctx["workspace_usage"] is usage and "workspace_department_trend" not in ui.ctx


def test_project_dashboard_ignores_late_workspace_and_honors_auth_expiry(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """組織の変更後・権限喪失後の応答を表示に残さない。"""
    data = directory()
    data["my_units"] = ["p"]
    screen(portal_module, "dashboard", data)
    module = portal_module("actions.dashboard_projects")
    me = {"subject": "alice", "projects": ["p"]}
    module.ctx.update(me={**me, "admin": True})
    load = AsyncMock()
    monkeypatch.setattr(module, "load", load)
    asyncio.run(module.select_dashboard_project())
    assert "dashboard_project_choice" not in module.ctx
    load.assert_not_awaited()

    async def exercise() -> None:
        for failed in (False, True):
            module.ctx.update(me=me, dashboard_project_choice=("alice", "p"))
            entered, returned = asyncio.Event(), asyncio.Event()

            async def slow() -> dict[str, Any]:
                entered.set()
                await returned.wait()
                if failed:
                    raise module.ResponseError(status=503)
                return data

            monkeypatch.setattr(module.organization_api, "workspace", slow)
            pending = asyncio.create_task(module.load_project_dashboard("dashboard"))
            await entered.wait()
            module.ctx["me"] = {"subject": "other", "projects": ["p"]}
            returned.set()
            assert await pending
            assert "dashboard_project" not in module.ctx

    asyncio.run(exercise())
    module.ctx.update(me=me, dashboard_project_choice=("alice", "p"))
    monkeypatch.setattr(
        module.organization_api, "workspace", AsyncMock(side_effect=module.ResponseError(status=401))
    )
    with pytest.raises(module.ResponseError):
        asyncio.run(module.load_project_dashboard("dashboard"))
    monkeypatch.setattr(module.organization_api, "workspace", AsyncMock(return_value=data))
    monkeypatch.setattr(
        module.activity_api, "metrics", AsyncMock(side_effect=module.ResponseError(status=401))
    )
    monkeypatch.setattr(module.activity_api, "logs", AsyncMock(return_value=[]))
    monkeypatch.setattr(module.activity_api, "active_access_right_count", AsyncMock(return_value={}))
    monkeypatch.setattr(module.access_api, "requests", AsyncMock(return_value=[]))
    with pytest.raises(module.ResponseError):
        asyncio.run(module.load_project_dashboard("dashboard"))
    assert "dashboard_project" not in module.ctx


@pytest.mark.parametrize(
    ("state", "destination"),
    [
        pytest.param(
            "live",
            "api/new",
            marks=pytest.mark.case_detail("同じ提供元と商品の利用可能な後継版に戻る。"),
        ),
        pytest.param(
            "missing", "inventory", marks=pytest.mark.case_detail("再取得に失敗した後継を選択しない。")
        ),
        pytest.param(
            "expired",
            "inventory",
            marks=pytest.mark.case_detail("該当環境の提供期限を過ぎた後継を選択しない。"),
        ),
        pytest.param(
            "different", "inventory", marks=pytest.mark.case_detail("別商品の後継を選択しない。")
        ),
    ],
)
def test_deleted_version_rechecks_successor_with_same_offer(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    state: str,
    destination: str,
) -> None:
    """旧版削除後に、現在も同じ条件を満たす後継だけへ戻る。"""
    action = portal_module("actions.listing_detail")
    old = {
        "id": "old",
        "revision": 2,
        "owner": "provider",
        "version_root": "family",
        "provider_version_status": {"sandbox": {"successor_published": True, "successor": "new"}},
    }
    successor = {
        "id": "new",
        "owner": "provider",
        "version_root": "other" if state == "different" else "family",
        "published": True,
        "suspended": False,
        "provider_version_status": {
            "sandbox": {"accepting_requests": True, "deadline_reached": state == "expired"}
        },
    }
    get = AsyncMock(return_value=successor)
    if state == "missing":
        get.side_effect = action.ResponseError(status=404)
    delete, go = AsyncMock(), AsyncMock()
    monkeypatch.setattr(action.products_api, "asset", get)
    monkeypatch.setattr(action.products_api, "delete_asset", delete)
    monkeypatch.setattr(action, "go", go)
    asyncio.run(action.confirm_delete_listing(old))
    delete.assert_awaited_once_with("old", 2)
    get.assert_awaited_once_with("new")
    go.assert_awaited_once_with(destination)
    assert "監査記録は保持" in action.ctx["message"]
