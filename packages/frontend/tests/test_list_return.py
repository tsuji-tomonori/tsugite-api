"""詳細画面の一覧リンクの配置・文言・遷移先を共通レイアウトで検証する。"""

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import render
from test_required_guide import PortalModule, profile, visible_text


def test_detail_list_return(portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch) -> None:
    """直接開いた詳細でも、本文の最初に閲覧可能な一覧へのリンクが一つ表示される。"""
    ui = portal_module("runtime.portal_ui")
    shell = portal_module("runtime.portal_shell")
    registry = portal_module("routing.screen_registry")
    user = profile(admin=True)
    user["allowed_screens"] = list(registry.screens())
    ui.ctx.update(me=user, config={"demo": True}, message="操作結果")
    window = Mock()
    monkeypatch.setattr(ui, "window", window)
    monkeypatch.setattr(shell, "window", window)
    for page, target, label in (
        ("api/example", "catalog", "APIカタログ"),
        ("logs/example", "logs", "アクセスログ一覧"),
        ("audit-logs/example", "audit-logs", "監査履歴一覧"),
        ("guide/unknown", "guide", "使い方ガイド"),
        ("member-profile/example", "members", "ユーザー管理"),
        ("departments/detail/team", "departments", "部署一覧"),
        ("projects/detail/team", "projects", "プロジェクト一覧"),
        ("attributes/region/detail/east", "attributes/region", "属性値一覧"),
        ("tasks/INQ-example", "tasks", "タスクボード"),
        ("console/example", "console", "APIクライアント"),
        ("departments/page/2", "", ""),
        ("tasks", "", ""),
    ):
        window.location = SimpleNamespace(hash="#/" + page)
        screen = registry.resolve(page)
        monkeypatch.setattr(
            shell,
            "resolve",
            lambda path, s=screen: (
                replace(s, view=lambda: None, title="対象画面")
                if path == page
                else registry.resolve(path)
            ),
        )
        dom = render(shell.Portal.populate, Mock())[1]
        content = next(
            n for n in dom.getElementsByTagName("section") if n.getAttribute("class") == "content"
        )
        links = [
            n for n in content.getElementsByTagName("a") if n.getAttribute("class") == "list-return"
        ]
        if not target:
            assert not links, page
            continue
        assert links == [content.firstChild], page
        assert links[0].getAttribute("href") == "#/" + target, page
        assert visible_text(links[0]) == label + "へ戻る", page


def test_registration_heading_sets_list_return_target(portal_module: PortalModule) -> None:
    """新規登録ボタンだけが復帰時の起点となり、通常ボタンには位置を記録しない。"""
    register = portal_module("pages.provider.inventory").register_link
    btn = portal_module("components.controls").btn

    def controls() -> None:
        btn("通常の操作", None, intent="view")
        register()

    normal, opening = render(controls)[1].getElementsByTagName("button")
    assert not normal.hasAttribute("data-list-row")
    assert visible_text(opening) == "APIを登録"
    assert opening.getAttribute("type") == "button"
    assert opening.getAttribute("data-list-row") == "#/register"


def test_member_list_states(portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch) -> None:
    """未登録・該当なしと一時障害・競合・権限喪失を区別し、以前の名簿を表示しない。"""
    page = portal_module("pages.organization.members")
    view = portal_module("components.members")
    ui = portal_module("runtime.portal_ui")
    api = portal_module("apis.organization")
    client = portal_module("apis.client")
    ui.ctx.update(me=profile(admin=True), members={"items": [], "next": ""})
    assert "登録ユーザーはいません" in visible_text(render(view.members_view)[1])
    ui.ctx["member_prefix"] = "team-"
    assert "条件に一致するユーザーはいません" in visible_text(render(view.members_view)[1])
    fetch = AsyncMock(
        side_effect=[
            client.ResponseError("応答なし", status=503),
            {"items": [], "next": ""},
            client.ResponseError(status=409),
            client.ResponseError(status=403),
        ]
    )
    monkeypatch.setattr(api, "members", fetch)
    ui.ctx.update(member_cursor="second", member_cursors=["", "second"])
    asyncio.run(page.load_members("members"))
    assert "members" not in ui.ctx
    failure = visible_text(render(view.members_view)[1])
    assert "応答なし" in failure and "一覧を再試行" in failure
    asyncio.run(page.load_members("members"))
    assert fetch.await_args_list[0] == fetch.await_args_list[1]
    assert fetch.await_args_list[1].args == ("cursor=second&prefix=team-",)
    assert "member_failure" not in ui.ctx and "member_error" not in ui.ctx
    asyncio.run(page.load_members("members"))
    conflict = visible_text(render(view.members_view)[1])
    assert "先頭から読み直す" in conflict and "一覧を再試行" not in conflict
    asyncio.run(page.load_members("members"))
    denied = render(view.members_view)[1]
    assert "閲覧する権限がありません" in visible_text(denied)
    assert not denied.getElementsByTagName("button") and not denied.getElementsByTagName("table")


def test_member_page_focuses_current_results(
    portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """名簿の取得に成功して同じ画面にいる場合だけ、新しい結果にフォーカスする。"""
    actions = portal_module("actions.members")
    ui = portal_module("runtime.portal_ui")
    fetch = AsyncMock()
    screen = Mock(return_value="members")
    monkeypatch.setattr(actions, "load", fetch)
    monkeypatch.setattr(actions, "route", screen)
    ui.ctx["members"] = {"items": [], "next": ""}
    asyncio.run(actions.member_page("next"))
    assert ui.ctx["member_cursor"] == "next"
    assert ui.ctx.pop("navigation_focus") == "list-results"

    screen.return_value = "member-profile/example"
    asyncio.run(actions.member_page("another"))
    assert "navigation_focus" not in ui.ctx

    screen.return_value = "members"
    ui.ctx.pop("members")
    asyncio.run(actions.member_page("failed"))
    assert "navigation_focus" not in ui.ctx
    assert fetch.await_count == 3
