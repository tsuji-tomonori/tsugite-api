"""APIキーの発行先と招待先を、現在の利用者に許可された候補と照合する。"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_people_credentials import control, options
from test_required_people_support import Buttons, Module, Record, content, member, unit, workspace


def directory() -> Record:
    """担当部署の配下と、所属していても管理できない別部署のプロジェクトを用意する。"""
    return workspace(
        [
            unit("supply", "物流部"),
            unit("stock", "在庫管理", "project", "supply"),
            unit("orders", "受注管理", "project", "supply"),
            unit("finance", "経理", "project"),
        ],
        leads=["supply"],
    )


def test_key_project_switch(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> None:
    """初期表示では先頭の所属を選び、管理下の別の発行先を選ぶとその条件で表示し直す。"""
    page = portal_module("pages.consumer.key_create")
    views = portal_module("components.credential_views")
    page.ctx["me"] = {**member(), "projects": ["stock", "orders", "finance"]}
    monkeypatch.setattr(page.organization_api, "workspace", AsyncMock(return_value=directory()))
    first, second = options(manager=True, limit=60), options(manager=True, limit=20)
    fetch = AsyncMock(side_effect=[first, first, second])
    monkeypatch.setattr(page.access_api, "options", fetch)
    buttons = Buttons(portal_module("components.controls"))
    monkeypatch.setattr(page, "btn", buttons)
    asyncio.run(page.load_projects("keys/create"))
    fetch.assert_awaited_once_with("stock")
    doc = render(page.create_key)[1]
    assert content(control(doc, "cred-policy-cap")).endswith("60分")
    assert "受注管理" in buttons.callbacks, "[credential-managed-child] 担当部署の配下を選択できる"
    assert "経理" not in buttons.callbacks and "本人の利用申請" not in buttons.callbacks
    assert "在庫管理" in [content(el) for el in doc.getElementsByTagName("strong")]

    values = {"credential-project": "stock", "cred-mode": "system"}
    monkeypatch.setattr(views, "val", values.__getitem__)
    form = SimpleNamespace(inert=False)
    monkeypatch.setattr(views, "document", SimpleNamespace(getElementById=lambda key: form))
    buttons.click("発行条件を確認")
    assert page.ctx.pop("keep_form")
    buttons.click("受注管理")
    fetch.assert_awaited_with("orders")
    assert not form.inert and not page.ctx.get("keep_form")
    doc = render(page.create_key)[1]
    assert content(control(doc, "cred-heading")) == "システム認証"
    assert content(control(doc, "cred-policy-cap")).endswith("20分")
    assert "受注管理" in [content(el) for el in doc.getElementsByTagName("strong")]


def test_unavailable_first_project(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> None:
    """先頭の所属の発行条件を取得できなくても別の所属を選び直して入力を始められる。"""
    page = portal_module("pages.consumer.key_create")
    views = portal_module("components.credential_views")
    page.ctx["me"] = {**member(), "projects": ["stock", "finance"]}
    monkeypatch.setattr(page.organization_api, "workspace", AsyncMock(return_value=directory()))
    fetch = AsyncMock(side_effect=[page.ResponseError(status=403), options(manager=False, limit=30)])
    monkeypatch.setattr(page.access_api, "options", fetch)
    buttons = Buttons(portal_module("components.controls"))
    monkeypatch.setattr(page, "btn", buttons)
    asyncio.run(page.load_projects("keys/create"))
    doc = render(page.create_key)[1]
    assert "経理" in content(control(doc, "credential-project"))
    assert "APIキーを発行" not in buttons.callbacks
    monkeypatch.setattr(views, "val", lambda key: "finance")
    buttons.click("発行条件を確認")
    fetch.assert_awaited_with("finance")
    doc = render(page.create_key)[1]
    assert "APIキーを発行" in buttons.callbacks
    assert "システム認証" not in content(doc)


def test_key_workspace_for_current_session(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """所属の取得中に利用者が切り替わったら、新しい利用者の表示名を前の応答で上書きしない。"""
    page = portal_module("pages.consumer.key_create")
    page.ctx["me"] = member()
    current = workspace([unit("stock", "別の所属先", "project")])

    async def late_directory() -> Record:
        page.ctx.update(me={**member(), "subject": "next"}, workspace=current)
        return directory()

    monkeypatch.setattr(page.organization_api, "workspace", late_directory)
    fetch = AsyncMock()
    monkeypatch.setattr(page.access_api, "options", fetch)
    asyncio.run(page.load_projects("keys/create"))
    assert page.ctx["workspace"] is current, "[credential-workspace-owner] 前の利用者の所属を表示しない"
    fetch.assert_not_awaited()


def test_invite_project_names(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> None:
    """招待可能な所属だけを名称で示し、組織の再取得に失敗したときは古い表示名を使わない。"""
    page = portal_module("pages.organization.member_invite")
    page.ctx["me"] = member(admin=True)
    service = page.organization_api
    monkeypatch.setattr(service, "members", AsyncMock(return_value={"projects": ["orders"]}))
    monkeypatch.setattr(
        service, "workspace", AsyncMock(side_effect=[directory(), page.ResponseError(status=403)])
    )
    asyncio.run(page.load_projects("members/create"))
    assert page.ctx["invite_project_names"] == {"orders": "受注管理"}, (
        "[invitation-permitted-names] 招待先だけに表示名を付ける"
    )
    doc = render(page.member_invite)[1]
    assert "受注管理" in content(control(doc, "member-project"))
    assert "在庫管理" not in content(doc)
    asyncio.run(page.load_projects("members/create"))
    doc = render(page.member_invite)[1]
    assert "orders" in content(control(doc, "member-project")) and "受注管理" not in content(doc)
