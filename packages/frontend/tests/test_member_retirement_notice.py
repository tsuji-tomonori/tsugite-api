"""削除の応答と操作画面が確定した場合だけ、対象者を示す結果を表示する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType
from unittest.mock import AsyncMock, Mock

import pytest

Module = Callable[[str], ModuleType]


@pytest.mark.parametrize(
    ("status", "body", "confirmed"),
    [
        pytest.param(
            200,
            {"deleted": True},
            True,
            id="confirmed",
            marks=pytest.mark.case_detail("実際の確定応答だけを受理する。"),
        ),
        pytest.param(
            202,
            {"deleted": True},
            False,
            id="accepted",
            marks=pytest.mark.case_detail("受付中は完了扱いしない。"),
        ),
        pytest.param(
            200,
            {"deleted": False},
            False,
            id="not-deleted",
            marks=pytest.mark.case_detail("未削除は完了扱いしない。"),
        ),
        pytest.param(
            200,
            [],
            False,
            id="bad-shape",
            marks=pytest.mark.case_detail("想定外の応答形式は完了扱いしない。"),
        ),
    ],
)
def test_member_retirement_acknowledgement_is_exact(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, status: int, body: object, confirmed: bool
) -> None:
    """正規通信のHTTP 200かつdeleted:trueだけを削除の確定応答として扱う。"""
    client = portal_module("apis.client")
    organization = portal_module("apis.organization")
    response = Mock(ok=True, status=status, headers={}, json=AsyncMock(return_value=body))
    fetch = AsyncMock(return_value=response)
    monkeypatch.setattr(client, "screen_headers", lambda: {})
    monkeypatch.setattr(client, "store", Mock(getItem=Mock(return_value=None)))
    monkeypatch.setattr(client, "pyfetch", fetch)
    if confirmed:
        assert asyncio.run(organization.remove_member("target/slash")) is None
    else:
        with pytest.raises(client.ResponseError, match="確定結果を確認できませんでした"):
            asyncio.run(organization.remove_member("target/slash"))
    fetch.assert_awaited_once_with("/api/members/target%2Fslash", method="DELETE", headers={})


@pytest.mark.parametrize(
    ("state", "full_name", "message"),
    [
        pytest.param(
            "same",
            "合成 退任担当",
            "合成 退任担当（target@example.test）",
            id="same",
            marks=pytest.mark.case_detail("同じ管理者の名簿で氏名とアカウントを示す。"),
        ),
        pytest.param(
            "same",
            None,
            "target@example.test",
            id="unnamed",
            marks=pytest.mark.case_detail("氏名がなければ実在のアカウントだけを示す。"),
        ),
        pytest.param(
            "departed",
            None,
            "",
            id="departed",
            marks=pytest.mark.case_detail("操作中に別の画面を開いても結果を表示しない。"),
        ),
        pytest.param(
            "other-user",
            None,
            "",
            id="other-user",
            marks=pytest.mark.case_detail("操作中に利用者が変わっても結果を表示しない。"),
        ),
        pytest.param(
            "not-admin",
            None,
            "",
            id="not-admin",
            marks=pytest.mark.case_detail("更新後の権限がなければ結果を表示しない。"),
        ),
        pytest.param(
            "no-user",
            None,
            "",
            id="no-user",
            marks=pytest.mark.case_detail("再取得後に本人を確認できないと結果を表示しない。"),
        ),
        pytest.param(
            "other-page",
            None,
            "",
            id="other-page",
            marks=pytest.mark.case_detail("再取得の間に画面が変わっても結果を表示しない。"),
        ),
        pytest.param(
            "new-admin",
            None,
            "",
            id="new-admin",
            marks=pytest.mark.case_detail("再取得後の別管理者に結果を表示しない。"),
        ),
    ],
)
def test_member_retirement_notice_stays_with_current_admin(
    portal_module: Module,
    monkeypatch: pytest.MonkeyPatch,
    state: str,
    full_name: str | None,
    message: str,
) -> None:
    """確定通知は削除した管理者が、移動せずに戻った名簿にだけ表示する。"""
    ui = portal_module("runtime.portal_ui")
    actions = portal_module("actions.members")
    org = portal_module("apis.organization")
    location = "members/manage/target"

    async def commit(subject: str) -> None:
        nonlocal location
        assert subject == "target"
        if state == "departed":
            location = "catalog"
        if state == "other-user":
            ui.ctx["me"] = {"subject": "other", "admin": True}

    async def go(path: str) -> None:
        nonlocal location
        assert path == "members"
        location = "catalog" if state == "other-page" else path
        if state == "not-admin":
            ui.ctx["me"]["admin"] = False
        if state == "no-user":
            ui.ctx["me"] = None
        if state == "new-admin":
            ui.ctx["me"]["subject"] = "other"

    ui.ctx.update(me={"subject": "admin", "admin": True}, message="")
    monkeypatch.setattr(actions, "route", lambda: location)
    monkeypatch.setattr(actions, "go", go)
    monkeypatch.setattr(org, "remove_member", commit)
    asyncio.run(
        actions.member_remove(
            {"username": "target@example.test", "subject": "target", "full_name": full_name}
        )
    )
    expected = f"{message} を削除しました。発行済みの個人トークンも利用できません。" if message else ""
    assert ui.ctx["message"] == expected
