"""詳細画面の一覧リンクの配置・文言・遷移先を共通レイアウトで検証する。"""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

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
