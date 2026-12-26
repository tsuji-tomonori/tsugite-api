"""組織一覧と移管・廃止前の読み取り表示を検証する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_workspace_screens import directory, screen


def test_summary_counts_use_only_the_admin_current_page(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """管理者の現在ページのみ取得し、未知を人数ゼロやリーダーなしと混同しない。"""
    data = directory()
    data["admin"] = True
    page = screen(portal_module, "departments/page/2", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["admin"] = True
    api = AsyncMock(
        side_effect=[data, {"units": [{"unit_id": "d10", "member_count": 0, "leaders": None}]}]
    )
    monkeypatch.setattr(portal_module("apis.client"), "api", api)
    asyncio.run(portal_module("actions.workspace").load_workspace("departments/page/2"))
    assert [call.args[0] for call in api.await_args_list] == [
        "/workspace",
        "/workspace/unit-summaries?keys=d10",
    ]
    _, dom = render(page.view)
    markup = dom.toxml()
    assert "人数" in markup and "リーダー" in markup and "0人" in markup and "未確認" in markup
    ui.ctx["me"]["admin"] = False
    markup = render(page.view)[1].toxml()
    assert "人数" not in markup and "リーダー" not in markup and "0人" not in markup


def test_summary_rejects_an_older_request_for_the_same_page(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同じページに戻っても、古い応答で現在の所属集計を置き換えない。"""
    data = directory()
    data["admin"] = True
    screen(portal_module, "departments", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["admin"] = True
    workspace = portal_module("actions.workspace")
    api = portal_module("apis.organization")
    monkeypatch.setattr(api, "workspace", AsyncMock(return_value=data))

    async def exercise() -> None:
        entered, done = asyncio.Event(), asyncio.Event()
        calls: list[list[str]] = []

        async def summary(keys: list[str]) -> dict[str, Any]:
            calls.append(keys)
            if len(calls) == 1:
                entered.set()
                await done.wait()
                return {"units": [{"unit_id": "d00", "member_count": 99, "leaders": []}]}
            return {"units": [{"unit_id": "d10", "member_count": 2, "leaders": ["花子"]}]}

        monkeypatch.setattr(api, "unit_summaries", summary)
        first = asyncio.create_task(workspace.load_workspace("departments"))
        await entered.wait()
        ui.ctx["directory_descending"] = {"departments": True}
        await workspace.load_workspace("departments")
        done.set()
        await first
        assert calls == [
            [f"d{i:02}" for i in range(10)],
            [f"d{i:02}" for i in range(10, 0, -1)],
        ]
        assert set(ui.ctx["workspace_summaries"][3]) == {"d10"}

    asyncio.run(exercise())


def test_unavailable_lifecycle_preview_preserves_blocker_and_rejects_stale_result(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """移管先変更後の古い影響を表示せず、件数が不明な拒否理由は隠さない。"""
    data = directory()
    data["admin"] = True
    screen(portal_module, "departments/detail/d00", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["admin"] = True
    module = portal_module("components.workspace_lifecycle")
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=lambda _id: None))
    paths = {"d00": "部", "d01": "先一", "d02": "先二"}
    candidates = [("d01", "先一"), ("d02", "先二")]

    def preview() -> Any:
        return module.LifecyclePreview("d00", paths, candidates)

    async def exercise() -> None:
        entered, done = asyncio.Event(), asyncio.Event()
        selection = {"key": "d01"}
        monkeypatch.setattr(module, "value", lambda _id: selection["key"])

        async def fetch(_endpoint: str, destination: str) -> dict[str, Any]:
            if destination == "d01":
                entered.set()
                await done.wait()
            return {
                "source": "d00",
                "destination": destination,
                "impacts": None,
                "blockers": ["移管を確認できません"],
                "source_member_count": 0,
                "destination_member_count": None,
            }

        monkeypatch.setattr(portal_module("apis.organization"), "lifecycle_preview", fetch)
        current = preview()
        first = asyncio.create_task(current.inspect(True))
        await entered.wait()
        selection["key"] = "d02"
        current.change(SimpleNamespace(target=SimpleNamespace(value="d02")))
        await preview().inspect(True)
        done.set()
        await first
        assert ui.ctx["workspace_lifecycle"]["destination"] == "d02"
        _, dom = render(preview().controls)
        markup = dom.toxml()
        assert "移管先：先二" in markup and "移管先：先一" not in markup
        assert "影響件数：未確認" in markup and "移管を確認できません" in markup
        assert "現在の直接所属：0人" in markup and "移管先の直接所属：未確認" in markup
        await preview().close()
        assert not preview().open and preview().expanded and preview().destination == "d02"

    asyncio.run(exercise())


def test_deletion_keeps_internal_blocker_count_distinct_from_unknown_members(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """内部記録に削除を妨げる人がいなくても、外部も含めた現在人数を0人と断定しない。"""
    data = directory()
    data["admin"] = True
    screen(portal_module, "departments/detail/d00", data)
    portal_module("runtime.portal_ui").ctx["me"]["admin"] = True
    module = portal_module("components.workspace_lifecycle")
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=lambda _id: None))
    monkeypatch.setattr(module, "value", lambda _id: "")
    fetch = AsyncMock(
        return_value={
            "source": "d00",
            "destination": None,
            "source_member_count": None,
            "destination_member_count": None,
            "impacts": {
                "memberships": 0,
                "child_units": 0,
                "products": 0,
                "review_routes": 0,
                "pending_requests": 0,
                "approved_grants": 0,
                "credentials": 0,
                "connection_settings": 1,
                "monitoring_rules": 0,
                "credential_limits": 0,
            },
            "blockers": ["接続設定を確認してください"],
        }
    )
    monkeypatch.setattr(portal_module("apis.organization"), "lifecycle_preview", fetch)
    asyncio.run(module.LifecyclePreview("d00", {"d00": "部"}, []).inspect(False))
    preview = module.LifecyclePreview("d00", {"d00": "部"}, [])
    fetch.assert_awaited_once_with("d00", "")
    _, dom = render(preview.controls)
    markup = dom.toxml()
    assert "現在の直接所属：未確認" in markup and "現在の直接所属：0人" not in markup
    totals = {
        term.firstChild.nodeValue: value.firstChild.nodeValue
        for term, value in zip(
            dom.getElementsByTagName("dt"), dom.getElementsByTagName("dd"), strict=True
        )
        if term.firstChild is not None and value.firstChild is not None
    }
    assert totals["削除を妨げる直接所属者（内部記録による既存判定）"] == "0件"
    assert "接続設定を確認してください" in markup


@pytest.mark.parametrize(
    ("operation", "count", "blockers"),
    [
        pytest.param(
            "削除",
            None,
            ["接続設定を確認してください"],
            id="unknown-members",
            marks=pytest.mark.case_detail("取得できない直接所属人数を未確認と表示する。"),
        ),
        pytest.param(
            "削除",
            0,
            [],
            id="known-zero",
            marks=pytest.mark.case_detail("取得できた0人は確認済みの値として表示する。"),
        ),
        pytest.param(
            "移管",
            8,
            [],
            id="transfer-not-used-for-deletion",
            marks=pytest.mark.case_detail("移管の人数を廃止確認に流用しない。"),
        ),
    ],
)
def test_project_retirement_dialog_shows_only_the_current_delete_preview(
    portal_module: Callable[[str], ModuleType], operation: str, count: int | None, blockers: list[str]
) -> None:
    """別操作の集計は表示せず、把握できない所属数を0人にしない。"""
    data = directory()
    data["admin"] = True
    screen(portal_module, "projects/detail/p", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["admin"] = True
    module = portal_module("components.workspace_lifecycle")
    ui.ctx["workspace_lifecycle"] = {
        "context": ("projects/detail/p", "alice", "p"),
        "operation": operation,
        "destination": "other" if operation == "移管" else "",
        "result": {
            "source": "p",
            "source_member_count": count,
            "impacts": {key: 0 for key, _ in module.IMPACTS},
            "blockers": blockers,
        },
    }
    view = module.LifecyclePreview("p", {"p": "合成組織 / 計画"}, [])
    assert view.project_removal_current()
    dialog = render(view.project_removal, AsyncMock())[1].getElementsByTagName("dialog")[0].toxml()
    assert "削除対象：合成組織 / 計画（p）" in dialog
    assert "廃止した識別子は再使用できません。" in dialog
    if operation == "移管":
        assert "現在の直接所属：未確認" in dialog
        assert "影響件数：未確認" in dialog and "8人" not in dialog and "<dd" not in dialog
    else:
        assert "削除を妨げる直接所属者（内部記録による既存判定）" in dialog and "<dd" in dialog
        assert ("現在の直接所属：0人" in dialog) is (count == 0)
        assert ("現在の直接所属：未確認" in dialog) is (count is None)
        assert ("接続設定を確認してください" in dialog) is bool(blockers)


def test_project_retirement_dialog_rejects_stale_workspace(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """管理者の切替や同じURLで一覧を読み直した時は、古い確認から操作しない。"""
    data = directory()
    data["admin"] = True
    screen(portal_module, "projects/detail/p", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["admin"] = True
    module = portal_module("components.workspace_lifecycle")
    view = module.LifecyclePreview("p", {"p": "計画"}, [])
    assert view.project_removal_current()
    ui.ctx["workspace"] = {**data}
    assert not view.project_removal_current()
    ui.ctx["workspace"] = data
    ui.ctx["me"]["admin"] = False
    assert not view.project_removal_current()
    ui.ctx["me"] = {"subject": "bob", "admin": True}
    assert not view.project_removal_current()


def test_project_product_counts_only_for_current_membership(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """公開一覧に表示できることと本人集計の対象を区別する。"""
    data = directory()
    data["units"].extend(dict(data["units"][-1], id=key, name=key) for key in ("other", "unknown"))
    data["my_units"] = ["p", "unknown"]
    page = screen(portal_module, "projects", data)
    ui = portal_module("runtime.portal_ui")
    ui.ctx["me"]["projects"] = ["p", "other", "unknown"]
    workspace = portal_module("actions.workspace")
    monkeypatch.setattr(workspace.organization_api, "workspace", AsyncMock(return_value=data))

    async def count(key: str) -> dict[str, Any]:
        return {"active_product_count": 0} if key == "p" else {}

    api = AsyncMock(side_effect=count)
    monkeypatch.setattr(workspace.activity_api, "active_access_right_count", api)
    asyncio.run(workspace.load_workspace("projects"))
    assert {call.args[0] for call in api.await_args_list} == {"p", "unknown"}
    assert ui.ctx["workspace_product_counts"][2] == {"p": 0, "unknown": None}
    markup = render(page.view)[1].toxml()
    assert "本人が利用できるAPI商品数" in markup
    assert ">0<" in markup and "未確認" in markup


def test_transfer_tab_keeps_only_the_current_destination(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """管理者が移管・削除を開閉すると、同じ組織で選んだ候補だけを再表示する。"""
    data = directory()
    data["admin"] = True
    page = screen(portal_module, "departments/detail/d01", data)
    module = portal_module("components.workspace_lifecycle")
    module.ctx["me"].update(admin=True, allowed_screens=["departments", "projects"])
    preview = module.LifecyclePreview("d01", {}, [("d02", "部署02")])
    panel = SimpleNamespace(hidden=True)
    nodes = {"unit-transfer": panel}
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=nodes.get))
    preview.change(SimpleNamespace(target=SimpleNamespace(value="d02")))
    button = SimpleNamespace()
    event = SimpleNamespace(currentTarget=button)
    rendered, _ = render(preview.transfer_tab)
    tag = next(tag for tag in rendered.refs.values() if tag.attrs.get("id") == "unit-transfer-tab")
    toggle = next(listener for _, name, listener in tag._added_event_listeners if name == "click")
    toggle(event)
    assert panel.hidden and button.ariaExpanded == "false"
    toggle(event)
    assert not panel.hidden and button.ariaExpanded == "true", "[transfer-open-panel]"
    assert preview.destination == "d02"
    assert module.LifecyclePreview("d03", {}, [("d02", "部署02")]).destination == ""
    markup = render(page.view)[1].toxml()
    assert 'aria-controls="unit-transfer"' in markup and 'id="unit-transfer"' in markup
