"""画面の配布・自動登録・表示を検証する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from xml.dom.minidom import Document
from zipfile import ZipFile

import pytest
from puepy.core import Tag
from test_components import render
from test_required_guide import profile

from packages.tools.packaging.build_frontend import bundle_styles, copy_app_modules


def test_new_screen_is_packaged_loaded_and_rendered(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """独立した画面ファイルを追加すると配布物に入り、URLからデータ取得と描画までできる。"""
    source = tmp_path / "source"
    pages = source / "pages"
    (pages / "discover").mkdir(parents=True)
    (pages / "discover/sample.py").write_text(
        'TITLE = "追加画面"\n'
        "from components.controls import field\n"
        "from runtime.portal_ui import ctx\n"
        "from routing.screen_registry import Screen\n"
        'async def fetch(page):\n    ctx["sample_path"] = page\n'
        'def view():\n    field("読み込み済み " + ctx["sample_path"], "sample")\n'
        'SCREENS = (Screen("sample", TITLE, view, fetch, group="APIを探す", order=85),)\n',
        encoding="utf-8",
    )
    (pages / "discover/sample.css").write_text(".sample { color: green; }")
    dist = tmp_path / "dist"
    files = copy_app_modules(source, dist)
    assert files == {"/portal.zip": "./*"}
    with ZipFile(dist / "portal.zip") as bundle:
        assert bundle.namelist() == ["pages/discover/sample.py"], "[portal-module-hierarchy]"
        bundle.extract("pages/discover/sample.py", dist)
    (dist / "ui.css").write_text(".shared { color: blue; }")
    bundle_styles(source, dist)
    css = (dist / "ui.css").read_text()
    assert css.index(".shared") < css.index(".sample")
    package = portal_module("pages.discover")
    monkeypatch.setattr(package, "__path__", [*package.__path__, str(dist / "pages/discover")])
    ui = portal_module("runtime.portal_ui")
    user = {**profile(), "allowed_screens": ["sample"]}
    ui.ctx.update(config={"demo": True}, me=user)
    window = portal_module("js").window
    window.location = SimpleNamespace(hash="#/sample")
    window.matchMedia = Mock()
    window.localStorage = Mock()
    api = AsyncMock(side_effect=[user, {"unread": 0}])
    monkeypatch.setattr(portal_module("apis.client"), "api", api)
    asyncio.run(portal_module("routing.portal_navigation").load())
    page = portal_module("runtime.portal_shell").Portal()
    with page:
        page.generate_children()
    with patch.object(Tag, "document", Document()):
        dom = page.render()
    assert dom.getElementsByTagName("h1")[0].firstChild.data == "追加画面"
    assert "読み込み済み sample" in dom.toxml()
    assert any(
        button.getAttribute("aria-current") == "page" and button.firstChild.data == "追加画面"
        for button in dom.getElementsByTagName("a")
    )

    ui.ctx.pop("sample_path")
    api.side_effect = [{**user, "allowed_screens": []}, {"unread": 0}]
    asyncio.run(portal_module("routing.portal_navigation").load())
    assert "sample_path" not in ui.ctx
    denied = portal_module("runtime.portal_shell").Portal()
    with denied:
        denied.generate_children()
    with patch.object(Tag, "document", Document()):
        denied_dom = denied.render()
    alerts = [
        node for node in denied_dom.getElementsByTagName("div") if node.getAttribute("role") == "alert"
    ]
    assert len(alerts) == 1 and "この画面を開く権限がありません" in alerts[0].toxml()
    assert "追加画面" not in denied_dom.toxml()


def test_screen_files_match_their_navigation_groups(portal_module: Callable[[str], ModuleType]) -> None:
    """全画面の置き場所をメニュー分類または親画面の分類と照合する。"""
    from pkgutil import iter_modules

    groups = portal_module("pages").GROUPS
    locations = {}
    for group in groups:
        package = portal_module(f"pages.{group}")
        for module in iter_modules(package.__path__):
            if group == "organization" and module.name == "login":
                continue
            (screen,) = portal_module(f"{package.__name__}.{module.name}").SCREENS
            locations[screen.path] = group
    for screen in portal_module("routing.screen_registry").screens().values():
        group = locations[screen.path]
        if screen.parent:
            assert group == locations[screen.parent], screen.path
        else:
            assert groups[group] == screen.group, screen.path


def test_existing_routes_and_role_menus(portal_module: Callable[[str], ModuleType]) -> None:
    """既存の固定・詳細URLを解決し、役割に応じたメニューを従来の順序で表示する。"""
    registry = portal_module("routing.screen_registry")
    user = profile()
    assert [registry.resolve(path).page_title() for path in ("departments", "projects")] == [
        "部署",
        "プロジェクト",
    ]
    menus = registry.menu(user)
    assert registry.resolve("home").page_title() == "ホーム"
    assert registry.resolve("chat").page_title() == "チャット"
    assert list(menus) == ["APIを探す", "APIを使う", "APIを提供する", "タスク", "組織・管理"]
    assert [s.path for s in menus["APIを探す"]] == ["catalog", "home", "chat", "guide"]
    assert [s.path for s in menus["APIを使う"]] == ["console", "keys", "dashboard", "logs"]
    assert [s.path for s in menus["タスク"]] == ["tasks", "mine", "inquiries", "notifications"]
    assert [s.path for s in menus["APIを提供する"]] == ["inbox"]
    assert "members" not in [s.path for s in menus["組織・管理"]]
    menus = registry.menu(profile(admin=True, owner=True))
    assert "members" in [s.path for s in menus["組織・管理"]]
    assert [s.path for s in menus["APIを提供する"]] == ["inventory", "inbox"]
    for path in ("api/stock", "edit/stock", "guide/keys"):
        assert registry.resolve(path).path == path.partition("/")[0] + "/"
    assert registry.resolve("register").parent == "inventory"
    assert registry.resolve("guide/keys").parent == "guide"
    assert registry.resolve("unknown") is None


def test_duplicate_screen_path_is_rejected(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """別の画面が登録済みのURLを使うと重複したパスを示して失敗する。"""
    (tmp_path / "duplicate.py").write_text(
        'from routing.screen_registry import Screen\nSCREENS = (Screen("catalog", "重複", lambda: None),)\n',
        encoding="utf-8",
    )
    package = portal_module("pages.discover")
    monkeypatch.setattr(package, "__path__", [*package.__path__, str(tmp_path)])
    with pytest.raises(ValueError, match="重複.*catalog"):
        portal_module("routing.screen_registry").screens()


def test_screen_policy_inventory(portal_module: Callable[[str], ModuleType]) -> None:
    """すべての画面がサーバーの認可定義に一度だけ登録される。"""
    from packages.backend.src.app.authorization.contract import bindings

    targets = bindings("screens")
    registry = portal_module("routing.screen_registry")
    assert sorted(targets) == sorted(registry.screens())
    assert not registry.resolve("members").visible({"admin": True})


def test_old_profile_uses_projection_only_for_missing_field(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """旧APIの完全な本人情報だけで互換表を参照し、現行APIの明示的な拒否を優先する。"""
    session = portal_module("apis.session")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "screen_projection.json").write_text('{"01000":["inventory"]}')
    user = {**profile(owner=True), "can_view_interest": False}
    del user["allowed_screens"]
    request = AsyncMock(side_effect=[user, {**user, "allowed_screens": []}, {"admin": True}])
    monkeypatch.setattr(session.client, "request_object", request)
    assert asyncio.run(session.me())["allowed_screens"] == ["inventory"]
    assert asyncio.run(session.me())["allowed_screens"] == []
    assert "allowed_screens" not in asyncio.run(session.me())


def test_history_checks_permission_before_restoring_previous_location(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """履歴の復元は直前のURLと最新の許可を使い、拒否後は保存済みの表示を破棄する。"""
    nav = portal_module("routing.portal_navigation")
    previous = "#/tasks/example"
    user = {**profile(), "allowed_screens": ["tasks"]}
    nav.ctx.update(me=user, loaded_hash=previous, board={"selected": "example"})
    nav.window.location = SimpleNamespace(hash="#/tasks")
    monkeypatch.setattr(
        nav.window, "matchMedia", Mock(return_value=SimpleNamespace(matches=True)), raising=False
    )
    nav.ctx["nav_open"] = True
    restore = Mock(side_effect=lambda: nav.ctx["loaded_hash"] == previous)
    screen = portal_module("routing.screen_registry").Screen(
        "tasks", "タスク", Mock(), AsyncMock(), restore_history=restore, clear_on_load=("board",)
    )
    monkeypatch.setattr(nav, "resolve", lambda _: screen)
    monkeypatch.setattr(
        nav.session_api, "me", AsyncMock(side_effect=[user, {**user, "allowed_screens": []}])
    )
    monkeypatch.setattr(nav.messages_api, "unread", AsyncMock(return_value={"unread": 0}))
    asyncio.run(nav.history_changed())
    restore.assert_called_once()
    assert nav.ctx["board"] == {"selected": "example"}
    asyncio.run(nav.history_changed())
    restore.assert_called_once()
    assert "board" not in nav.ctx


def test_quick_links_follow_role_and_screen_permissions(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """管理者の公開条件と通知配信を区別し、権限のない画面や役割の近道を作らない。"""
    menu = portal_module("components.portal_menu")
    window = portal_module("js").window
    window.location = SimpleNamespace(hash="#/inbox?settings=publication")
    allowed = ["inbox", "members", "notifications/create", "projects", "alerts", "catalog"]

    def links(admin: bool, screens: list[str]) -> dict[str, str]:
        user = {"admin": admin, "allowed_screens": screens}
        _, dom = render(menu.shortcuts, user, "inbox", "APIを提供する")
        return {
            anchor.getAttribute("href"): anchor.getAttribute("aria-current")
            for anchor in dom.getElementsByTagName("a")
        }

    quick = links(True, allowed)
    policy = "#/inbox?settings=publication"
    assert quick.get(policy) == "location", "[publication-quick-link]"
    assert "#/notifications/create" in quick and "#/inbox" not in quick
    assert "#/projects" in quick and "#/alerts" not in quick
    assert links(True, ["catalog"]) == {"#/catalog": "false"}
    normal = links(False, allowed)
    assert policy not in normal and "#/notifications/create" not in normal
    assert normal["#/inbox"] == "location"
