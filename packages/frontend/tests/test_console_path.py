"""パス入力の一時引継ぎを受け入れる境界を検証する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest


def approved_state(transfer: Any) -> dict[str, Any]:
    """同じ本人・公開版・操作・利用条件の読み込み後の状態を用意する。"""
    return {
        "console_path_pending": transfer,
        "console_mode": "approved",
        "me": {"subject": "reader"},
        "console_asset": {
            "id": "stock",
            "revision": 2,
            "environments": ["production"],
            "allowed_operations": ["GET /items/{sku}"],
        },
        "console_context": {"operation": "GET /items/{sku}", "env": "production", "project": "team"},
        "console_rights": [
            {"asset_id": "stock", "environment": "production", "project": "team", "status": "approved"}
        ],
    }


def test_console_path_draft_needs_explicit_current_transfer(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """同じ文脈で新しい一時値だけを渡し、画面を読み込むと消える。"""
    handoff = portal_module("runtime.console_path")
    draft = handoff.create_path_handoff(
        "reader",
        {"id": "stock", "revision": 2},
        "GET /items/{sku}",
        "production",
        "team",
        {"sku": "TS-01", "blank": ""},
    )
    assert draft is not None
    state = approved_state(draft)
    handoff.apply_path_handoff(state, draft, "console/stock")
    assert state["console_draft"] == {
        "params": {"path:sku": "TS-01"},
        "from_specification": True,
    }
    handoff.clear_path_handoff(state)
    assert "console_path_pending" not in state and "console_draft" not in state
    handoff.apply_path_handoff(state, draft, "console/stock")
    assert "console_draft" not in state
    state["console_draft"] = {"body": "既存の明示保存"}
    handoff.clear_path_handoff(state)
    assert state["console_draft"] == {"body": "既存の明示保存"}


@pytest.mark.parametrize(
    ("key", "replacement"),
    (
        pytest.param(
            "me",
            {"subject": "other"},
            id="boundary-01",
            marks=pytest.mark.case_detail("別の利用者では引き継がない"),
        ),
        pytest.param(
            "console_asset",
            {"id": "stock", "revision": 3, "environments": ["production"]},
            id="boundary-02",
            marks=pytest.mark.case_detail("別の改訂では引き継がない"),
        ),
        pytest.param(
            "console_asset",
            {"id": "other", "revision": 2, "environments": ["production"]},
            id="boundary-03",
            marks=pytest.mark.case_detail("別の商品では引き継がない"),
        ),
        pytest.param(
            "console_asset",
            {"id": "stock", "revision": 2, "environments": ["sandbox"]},
            id="boundary-04",
            marks=pytest.mark.case_detail("環境なしでは引き継がない"),
        ),
        pytest.param(
            "console_asset",
            {"id": "stock", "revision": 2, "environments": ["production"], "suspended": True},
            id="boundary-05",
            marks=pytest.mark.case_detail("停止中では引き継がない"),
        ),
        pytest.param(
            "console_asset",
            {"id": "stock", "revision": 2, "environments": ["production"], "allowed_operations": []},
            id="boundary-06",
            marks=pytest.mark.case_detail("操作不許可では引き継がない"),
        ),
        pytest.param(
            "console_context",
            {"operation": "GET /items", "env": "production", "project": "team"},
            id="boundary-07",
            marks=pytest.mark.case_detail("別の操作では引き継がない"),
        ),
        pytest.param(
            "console_context",
            {"operation": "GET /items/{sku}", "env": "sandbox", "project": "team"},
            id="boundary-08",
            marks=pytest.mark.case_detail("別の環境では引き継がない"),
        ),
        pytest.param(
            "console_context",
            {"operation": "GET /items/{sku}", "env": "production", "project": "other"},
            id="boundary-09",
            marks=pytest.mark.case_detail("別の所属では引き継がない"),
        ),
        pytest.param(
            "console_rights",
            [],
            id="boundary-10",
            marks=pytest.mark.case_detail("利用権なしでは引き継がない"),
        ),
        pytest.param(
            "console_rights",
            [{"asset_id": "stock", "project": "team", "environment": "production", "status": "revoked"}],
            id="boundary-11",
            marks=pytest.mark.case_detail("取消済み利用権では引き継がない"),
        ),
        pytest.param(
            "console_rights",
            [
                {
                    "asset_id": "stock",
                    "project": "team",
                    "environment": "production",
                    "status": "approved",
                    "subject": "other",
                }
            ],
            id="boundary-12",
            marks=pytest.mark.case_detail("他人の利用権では引き継がない"),
        ),
        pytest.param(
            "console_rights",
            [
                {
                    "asset_id": "stock",
                    "project": "other",
                    "environment": "production",
                    "status": "approved",
                }
            ],
            id="boundary-13",
            marks=pytest.mark.case_detail("別所属の利用権では引き継がない"),
        ),
        pytest.param(
            "console_draft",
            {"body": "既存の入力なので上書きしない"},
            id="boundary-14",
            marks=pytest.mark.case_detail("既存の入力ありでは引き継がない"),
        ),
        pytest.param(
            "console_mode",
            "direct",
            id="boundary-15",
            marks=pytest.mark.case_detail("URL直接指定では引き継がない"),
        ),
        pytest.param(
            "console_path_pending",
            None,
            id="boundary-16",
            marks=pytest.mark.case_detail("一時値なしでは引き継がない"),
        ),
    ),
)
def test_console_path_rejects_changed_subject_revision_and_scope(
    portal_module: Callable[[str], ModuleType],
    key: str,
    replacement: object,
) -> None:
    """人物、版、操作、利用条件、承認のいずれかが変われば入力を適用しない。"""
    handoff = portal_module("runtime.console_path")
    draft = handoff.create_path_handoff(
        "reader",
        {"id": "stock", "revision": 2},
        "GET /items/{sku}",
        "production",
        "team",
        {"sku": "TS-01"},
    )
    state = approved_state(draft)
    state[key] = replacement
    handoff.apply_path_handoff(state, draft, "console/stock")
    assert state.get("console_draft") == (replacement if key == "console_draft" else None)


def test_console_path_does_not_carry_empty_or_unversioned_input(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """公開版を照合できない場合と未入力時は一時値を作らない。"""
    handoff = portal_module("runtime.console_path")
    assert (
        handoff.create_path_handoff(
            "reader",
            {"id": "stock"},
            "GET /items/{sku}",
            "production",
            "team",
            {"sku": "TS-01"},
        )
        is None
    )
    assert (
        handoff.create_path_handoff(
            "reader",
            {"id": "stock", "revision": 2},
            "GET /items/{sku}",
            "production",
            "team",
            {"sku": ""},
        )
        is None
    )

    assert (
        handoff.create_path_handoff(
            None,
            {"id": "stock", "revision": 2},
            "GET /items/{sku}",
            "production",
            "team",
            {"sku": "TS-01"},
        )
        is None
    )
    assert (
        handoff.create_path_handoff(
            "reader",
            {"id": None, "revision": 2},
            "GET /items/{sku}",
            "production",
            "team",
            {"sku": "TS-01"},
        )
        is None
    )
    assert (
        handoff.create_path_handoff(
            "reader",
            {"id": "stock", "revision": True},
            "GET /items/{sku}",
            "production",
            "team",
            {"sku": "TS-01"},
        )
        is None
    )
    draft = handoff.create_path_handoff(
        "reader",
        {"id": "stock", "revision": 2},
        "GET /items/{sku}",
        "production",
        "team",
        {"sku": "TS-01"},
    )
    state = approved_state(draft)
    handoff.apply_path_handoff(state, draft, "console/other")
    assert "console_draft" not in state


def test_console_path_navigation_cleans_only_its_own_pending_state(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """遷移成功・失敗では自分の一時入力だけを消し、後から始めた別操作とは混同しない。"""
    nav = portal_module("routing.portal_navigation")
    handoff = portal_module("runtime.console_path")
    transfer = handoff.create_path_handoff(
        "reader",
        {"id": "stock", "revision": 2},
        "GET /items/{sku}",
        "production",
        "team",
        {"sku": "TS-01"},
    )
    assert transfer is not None
    later = object()
    win = Mock()
    win.matchMedia.return_value.matches = False
    monkeypatch.setattr(nav, "window", win)
    monkeypatch.setattr(nav, "route", lambda: "api/stock")
    monkeypatch.setattr(nav, "can_leave", lambda: True)

    async def simulate_load(*, console_path: object) -> None:
        assert console_path is transfer
        nav.ctx["console_path_pending"] = transfer

    monkeypatch.setattr(nav, "load", simulate_load)
    asyncio.run(nav.go("console/stock", console_path=transfer))
    assert "console_path_pending" not in nav.ctx
    win.history.pushState.assert_called_once_with(None, "", "#/console/stock")

    async def fails(*, console_path: object) -> None:
        assert console_path is transfer
        nav.ctx["console_path_pending"] = transfer
        raise ValueError("読み込みに失敗")

    monkeypatch.setattr(nav, "load", fails)
    with pytest.raises(ValueError, match="読み込みに失敗"):
        asyncio.run(nav.go("console/stock", console_path=transfer))
    assert "console_path_pending" not in nav.ctx

    async def newer(*, console_path: object) -> None:
        assert console_path is transfer
        nav.ctx["console_path_pending"] = later

    monkeypatch.setattr(nav, "load", newer)
    asyncio.run(nav.go("console/stock", console_path=transfer))
    assert nav.ctx["console_path_pending"] is later


@pytest.mark.parametrize(
    "change",
    [
        pytest.param("same", marks=pytest.mark.case_detail("同じ読み込みだけで引継ぎ")),
        pytest.param("page", marks=pytest.mark.case_detail("別画面への移動後は反映しない")),
        pytest.param("user", marks=pytest.mark.case_detail("別の利用者に変わったら反映しない")),
        pytest.param("anonymous", marks=pytest.mark.case_detail("ログアウト後は照会しない")),
    ],
)
def test_console_path_loader_fails_closed_on_changed_navigation(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    """承認済みデータを取得した時点のURLと利用者を再確認し、途中で変われば入力しない。"""
    nav = portal_module("routing.portal_navigation")
    handoff = portal_module("runtime.console_path")
    transfer = handoff.create_path_handoff(
        "reader",
        {"id": "stock", "revision": 2},
        "GET /items/{sku}",
        "production",
        "team",
        {"sku": "TS-01"},
    )
    assert transfer is not None
    nav.ctx.update(approved_state(transfer))
    user = {"subject": "reader", "allowed_screens": ["console"]}
    win = Mock()
    win.location.hash = "#/console/stock"
    monkeypatch.setattr(nav, "window", win)
    monkeypatch.setattr(nav, "route", lambda: "console/stock")
    monkeypatch.setattr(nav.session_api, "me", AsyncMock(return_value=user))
    monkeypatch.setattr(nav.messages_api, "unread", AsyncMock(return_value={"unread": 0}))

    async def data(page: str) -> None:
        assert page == "console/stock"
        if change == "page":
            win.location.hash = "#/catalog"
        if change == "user":
            nav.ctx["me"] = {"subject": "another"}

    monkeypatch.setattr(
        nav,
        "resolve",
        lambda _: SimpleNamespace(
            path="console/",
            visible=lambda actor: actor is user,
            load_data=data,
            clear_on_load=(),
            restore_history=None,
            parent="console",
        ),
    )
    monkeypatch.setattr(nav, "enter_inventory_detail", lambda *args, **kwargs: None)
    if change == "anonymous":
        nav.ctx["me"] = None
    asyncio.run(nav.load(console_path=transfer))
    if change == "same":
        assert nav.ctx["console_draft"]["params"] == {"path:sku": "TS-01"}
    else:
        assert "console_draft" not in nav.ctx
        if change == "anonymous":
            nav.session_api.me.assert_not_awaited()
