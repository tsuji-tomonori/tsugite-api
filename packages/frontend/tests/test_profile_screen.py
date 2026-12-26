"""プロフィールの表示権限と、保存時にブラウザーが送信する項目を検証する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_components import elements, render


def test_profile_reads_only_the_allowed_member(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """利用者には本人の編集欄を表示し、他者のプロフィールの読み込みと編集を制限する。"""
    profile = portal_module("actions.profile")
    member = {"email": "user@example.test", "full_name": "氏名", "display_name": "表示", "revision": 3}
    api = AsyncMock(return_value=member)
    monkeypatch.setattr(profile.organization_api, "profile", api)
    directory = AsyncMock(
        return_value={"units": [], "memberships": [], "my_units": [], "metadata_fields": []}
    )
    monkeypatch.setattr(profile.organization_api, "workspace", directory)
    screen = portal_module("components.profile")
    state: dict[str, Any] = {"me": {"admin": False, "subject": "user"}}
    monkeypatch.setattr(profile, "ctx", state)
    monkeypatch.setattr(screen, "ctx", state)
    page = "member-profile/other"
    monkeypatch.setattr(screen, "route", lambda: page)
    monkeypatch.setattr(profile, "route", lambda: page)
    asyncio.run(profile.load_profile(page))
    api.assert_not_awaited()
    directory.assert_not_awaited()
    dom = render(screen.view)[1]
    assert "権限が必要" in dom.toxml()
    assert not dom.getElementsByTagName("input")

    for page, endpoint, admin in (
        ("profile", "/me/profile", False),
        ("member-profile/other", "/members/other/profile", True),
    ):
        profile.ctx["me"]["admin"] = admin
        asyncio.run(profile.load_profile(page))
        api.assert_awaited_with(endpoint)
        dom = render(screen.view)[1]
        assert [item.getAttribute("value") for item in dom.getElementsByTagName("input")] == [
            "氏名",
            "表示",
        ]
        preview = elements(dom)
        assert preview["profile-full-name-preview"].firstChild.data == "氏名"
        assert preview["profile-display-name-preview"].firstChild.data == "表示"


def test_profile_preview_and_invalid_name(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """氏名を空にしても編集中の表示名を残し、保存せずに氏名欄へエラーを返す。"""
    screen = portal_module("components.profile")
    profile = portal_module("actions.profile")
    api = AsyncMock()
    monkeypatch.setattr(profile.organization_api, "update_profile", api)
    inputs = {"profile-display-name": " 仮の表示名 ", "profile-full-name": "　"}
    preview = {key + "-preview": SimpleNamespace() for key in inputs}
    preview.update({key: SimpleNamespace(value=text) for key, text in inputs.items()})
    preview["profile-initial"] = SimpleNamespace()
    monkeypatch.setattr(screen, "document", SimpleNamespace(getElementById=preview.__getitem__))
    monkeypatch.setattr(profile, "value", lambda key: inputs[key].strip())
    for key, text in inputs.items():
        screen.update_preview(SimpleNamespace(target=SimpleNamespace(id=key, value=text)))
    assert preview["profile-full-name-preview"].textContent == "未入力"
    assert preview["profile-initial"].textContent == "仮"
    assert preview["profile-display-name-preview"].textContent == "仮の表示名", (
        "[profile-preview-live] 編集中の表示名がプレビューに反映されません"
    )
    assert not preview["profile-full-name-preview"].hidden
    preview["profile-display-name"].value = ""
    preview["profile-full-name"].value = " テスト氏名 "
    screen.update_preview(None)
    assert preview["profile-display-name-preview"].textContent == "テスト氏名"
    assert preview["profile-initial"].textContent == "テ"
    assert preview["profile-full-name-preview"].hidden
    with pytest.raises(profile.client.FieldError) as failure:
        asyncio.run(profile.save("/me/profile", 4))
    assert failure.value.fields == {"profile-full-name": "氏名を入力してください"}, (
        "[profile-name-error] 氏名の入力欄に修正理由が結び付いていません"
    )
    api.assert_not_awaited()


def test_profile_save_preserves_revision_and_clears_blank_names(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """プロフィール更新で読み込み時の版を送り、空に戻した表示名を解除する。"""
    profile = portal_module("actions.profile")
    api = AsyncMock(return_value={"revision": 5})
    monkeypatch.setattr(profile.organization_api, "update_profile", api)
    monkeypatch.setattr(profile, "ctx", {})
    monkeypatch.setattr(
        profile, "value", {"profile-full-name": "新しい氏名", "profile-display-name": ""}.__getitem__
    )
    asyncio.run(profile.save("/me/profile", 4))
    api.assert_awaited_once_with(
        "/me/profile", {"revision": 4, "full_name": "新しい氏名", "display_name": None}
    )
    assert profile.ctx == {"member_profile": {"revision": 5}, "message": "プロフィールを保存しました"}


def test_header_shows_only_saved_name_for_current_account(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """個人メニューに表示する名前は本人の保存値を使い、別アカウントの応答を無視する。"""
    profile = portal_module("actions.profile")
    monkeypatch.setattr(profile, "ctx", {"me": {"subject": "active"}})
    read = AsyncMock(return_value={"subject": "active", "display_name": "表示名", "full_name": "氏名"})
    monkeypatch.setattr(profile.organization_api, "profile", read)
    asyncio.run(profile.load_header_name())
    read.assert_awaited_once_with("/me/profile")
    assert profile.ctx["header_name"] == ("active", "表示名")
    profile.remember_name({"subject": "active", "display_name": None, "full_name": "氏名"})
    profile.remember_name({"subject": "other", "display_name": "別の表示名"})
    assert profile.ctx["header_name"] == ("active", "氏名"), (
        "[header-name-owner] 他人の名前に置き換えない"
    )
    read.side_effect = profile.client.ResponseError("接続不能", status=503)
    asyncio.run(profile.load_header_name())
    read.side_effect = profile.client.ResponseError("認証期限切れ", status=401)
    with pytest.raises(profile.client.ResponseError, match="認証期限切れ"):
        asyncio.run(profile.load_header_name())
