"""利用権の既存画面から比較を開き、対象と確認だけを画面内に保持することを確かめる。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import elements, render
from test_managed_grant_group import managed_row, provider, target

if TYPE_CHECKING:
    from components.managed_grant_group import GrantReview
    from components.managed_grants_pair import ComparisonPage


@pytest.fixture
def managed_comparison(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> SimpleNamespace:
    """既存画面と同じルートを利用し、ブラウザーのイベント境界を代替する。"""
    pair = portal_module("components.managed_grants_pair")
    groups = portal_module("components.managed_grant_group")
    actions = portal_module("actions.managed_grant_review")
    module = portal_module("components.managed_grants")
    runtime = portal_module("runtime.portal_ui")
    window = portal_module("js").window
    window.location = SimpleNamespace(hash="#/managed-grants")
    rows = [managed_row("widget", "east"), managed_row("widget", "west")]
    targets = [target("widget", "east"), target("widget", "west")]
    pair.ctx.update(me=provider(), managed_grants=rows, loaded_hash="#/managed-grants", busy=False)
    reason = Mock(value="", readOnly=False)
    modal = Mock(open=False)

    def toggle(opened: bool) -> None:
        modal.open = opened

    modal.showModal.side_effect = lambda: toggle(True)
    modal.close.side_effect = lambda: toggle(False)
    nodes = {
        pair._DIALOG: modal,
        pair._REASON: reason,
        pair._OPEN: Mock(),
        pair._BACK: Mock(disabled=False),
        pair._CONFIRM: Mock(disabled=False),
        pair._RECEIPT: Mock(),
        pair._HEADING: Mock(),
        pair._SELECTION: Mock(),
        pair._COMPARISON: Mock(hidden=False),
        "managed-grants-revoke-error": Mock(textContent=""),
        "managed-grants-revoke-progress": Mock(textContent=""),
        "managed-grants-reload": Mock(),
        "managed-grants-open-comparison": Mock(),
    }
    monkeypatch.setattr(pair, "document", Mock(getElementById=nodes.get))
    monkeypatch.setattr(pair, "render", Mock())
    return SimpleNamespace(
        pair=pair,
        groups=groups,
        actions=actions,
        legacy=module,
        runtime=runtime,
        window=window,
        rows=rows,
        targets=targets,
        nodes=nodes,
        modal=modal,
        reason=reason,
        event=Mock(),
    )


def build_view(data: SimpleNamespace) -> tuple[ComparisonPage, GrantReview]:
    """前段のポータル取得で比較が許可された提供者と共有2件を用意する。"""
    page = data.pair.ComparisonPage()
    data.pair.ctx["managed_grants_compare"] = page
    grants = data.groups.paired_grants(data.rows, data.targets)
    view = data.groups.GrantReview(page.scope(), grants)
    page.comparison.review = view
    return page, view


def test_provider_comparison_entry_is_optional_on_ordinary_list(
    managed_comparison: SimpleNamespace,
) -> None:
    """通常の管理一覧と既存取消ボタンを維持し、単独提供者にだけ比較を表示する。"""
    data = managed_comparison
    initial = render(data.legacy.grants_view)[1]
    assert "managed-grants-open-comparison" in elements(initial)
    assert "取り消せる利用権限はありません" not in initial.toxml()
    assert len(initial.getElementsByTagName("table")) == 1
    data.pair.ctx["me"] = provider(leads=["team"])
    leader = render(data.legacy.grants_view)[1]
    assert "managed-grants-open-comparison" not in elements(leader)
    assert len(leader.getElementsByTagName("table")) == 1
    data.pair.ctx.update(me=provider(), managed_grants=data.rows[:1])
    assert "managed-grants-open-comparison" not in elements(render(data.legacy.grants_view)[1])
    data.pair.ctx["managed_grants_needs_read"] = True
    pending = render(data.legacy.grants_view)[1]
    assert "managed-grants-reload" in elements(pending)
    assert "一覧を読み直してから操作してください" in pending.toxml()
    assert not pending.getElementsByTagName("table")


def test_provider_comparison_detail_dialog_and_receipt_use_same_target(
    managed_comparison: SimpleNamespace,
) -> None:
    """左右の対象は既存の共有行だけ。取消後は確認済みの対象と最新の別行を示す。"""
    data = managed_comparison
    page, view = build_view(data)
    choose = render(data.legacy.grants_view)[1]
    assert "同じ商品・環境で比較するプロジェクトを選びます" in choose.toxml()
    assert [node.getAttribute("data-grant-row") for node in choose.getElementsByTagName("button")][
        1:
    ] == [
        "widget/east/production",
        "widget/west/production",
    ]
    page.select_grant(view.grants[0], data.event)
    assert data.nodes[data.pair._SELECTION].focus.called
    current = render(data.legacy.grants_view)[1]
    dialog = elements(current)["managed-grants-revoke-dialog"]
    assert dialog.tagName == "dialog" and not dialog.hasAttribute("open")
    assert "プロジェクト全体" in dialog.toxml()
    assert "他のプロジェクトの利用権は、この操作の対象外" in dialog.toxml()
    assert all("decision_reason" not in node.toxml() for node in current.getElementsByTagName("form"))
    assert "この操作の対象外：West" in current.toxml()
    page.open_dialog(data.event)
    assert data.reason.focus.called
    assert (confirmation := page.dialog) is not None
    assert view.begin(confirmation, page.scope(), "合成理由")
    reply = {
        "id": "widget/east/production",
        "asset_id": "widget",
        "project": "east",
        "environment": "production",
        "subject": None,
        "revision": 9,
        "status": "revoked",
    }
    assert view.finish(confirmation, page.scope(), reply, view.grants[1:]) is not None
    receipt = render(data.legacy.grants_view)[1]
    output = elements(receipt)
    assert "選択した共有利用権を取り消しました。" in output[data.pair._RECEIPT].toxml()
    assert "取消済み" in output[data.pair._SELECTION].toxml()
    assert data.pair._OPEN not in output
    assert "この操作の対象外：West" in receipt.toxml()
    page.back(data.event)
    assert "比較できる共有利用権はありません" in render(data.legacy.grants_view)[1].toxml()
    assert data.nodes[data.pair._HEADING].focus.called


def test_provider_native_dialog_cancels_normally_without_replacing_reason(
    managed_comparison: SimpleNamespace,
) -> None:
    """別のキーは奪わず、Escや戻るでは送信せず同じ対象・入力・フォーカスを保つ。"""
    data = managed_comparison
    page, view = build_view(data)
    page.open_dialog(data.event)
    data.modal.showModal.assert_not_called()
    page.select_grant(view.grants[0], data.event)
    page.open_dialog(data.event)
    assert data.modal.open and data.reason.value == ""
    data.reason.value = "合成理由"
    assert (blocked := page.dialog) is not None
    page.cancel(data.event)
    assert not data.modal.open and page.dialog is None
    assert not view.begin(blocked, page.scope(), "合成理由")
    assert data.reason.value == "合成理由"
    data.nodes[data.pair._OPEN].focus.assert_called_once()
    for key, composing, stops in (
        ("Escape", False, True),
        ("Escape", True, False),
        ("Tab", False, False),
    ):
        event = Mock(key=key, isComposing=composing)
        data.pair._modal_keyboard(event)
        assert event.stopPropagation.called is stops


def test_provider_controls_lock_after_one_submit_and_ignore_repeated_event(
    managed_comparison: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """理由がない確定は送らず、正規の理由で処理を始めると重ね操作を受け付けない。"""
    data = managed_comparison
    page, view = build_view(data)
    page.select_grant(view.grants[0], data.event)
    page.open_dialog(data.event)

    async def flow() -> None:
        called = asyncio.Event()

        async def confirm(*args: object) -> None:
            called.set()

        task = AsyncMock(side_effect=confirm)
        monkeypatch.setattr(page, "confirm_and_focus", task)
        data.reason.value = "   "
        page.submit(data.event)
        task.assert_not_called()
        assert "1〜1000文字" in data.nodes["managed-grants-revoke-error"].textContent
        data.reason.value = " 理由  "
        page.submit(data.event)
        await called.wait()
        assert data.reason.readOnly
        assert data.nodes[data.pair._CONFIRM].disabled
        assert data.nodes[data.pair._BACK].disabled
        assert data.nodes["managed-grants-revoke-progress"].textContent == "確認中です。"
        page.submit(data.event)
        page.cancel(data.event)
        task.assert_awaited_once_with(page.dialog, "理由")
        assert data.modal.open

    asyncio.run(flow())


@pytest.mark.parametrize(
    "status",
    (
        pytest.param("confirmed", marks=pytest.mark.case_detail("確認済みの結果のある比較を保持する。")),
        pytest.param(
            "unverified", marks=pytest.mark.case_detail("取得済みの最新の通常一覧だけを表示する。")
        ),
        pytest.param(
            "refresh-required",
            marks=pytest.mark.case_detail("再読できない場合は既存一覧からの操作を止める。"),
        ),
        pytest.param(
            "not-sent", marks=pytest.mark.case_detail("送信の前で止めた場合はその違いを案内する。")
        ),
        pytest.param(
            "stale", marks=pytest.mark.case_detail("同じ画面という前提を失った場合に確認を破棄する。")
        ),
    ),
)
def test_provider_renderer_distinguishes_revoke_results(
    managed_comparison: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, status: str
) -> None:
    """結果と現在表示できる一覧を混同せず、操作後に対話欄を閉じる。"""
    data = managed_comparison
    page, view = build_view(data)
    page.select_grant(view.grants[0], data.event)
    page.open_dialog(data.event)
    fresh = [data.rows[1]] if status in ("confirmed", "unverified") else None
    monkeypatch.setattr(
        page.comparison, "confirm", AsyncMock(return_value=data.actions.ReviewResult(status, fresh))
    )
    assert (confirmation := page.dialog) is not None
    asyncio.run(page.confirm(confirmation, "合成理由"))
    assert not data.modal.open and page.dialog is None
    if status == "confirmed":
        assert data.pair.ctx["managed_grants_compare"] is page
        assert data.pair.ctx["managed_grants"] == fresh
    elif status == "unverified":
        assert data.pair.ctx["managed_grants"] == fresh
        assert "照合できません" in data.pair.ctx["message"]
    elif status == "not-sent":
        assert data.pair.ctx["managed_grants"] is data.rows
        assert "取り消していません" in data.pair.ctx["message"]
    else:
        assert "managed_grants" not in data.pair.ctx
        assert data.pair.ctx["managed_grants_needs_read"] is True


def test_provider_navigation_drops_only_the_current_comparison(
    managed_comparison: SimpleNamespace,
) -> None:
    """履歴や失効前の呼出で、元のフォームや別画面の状態を変えない。"""
    data = managed_comparison
    assert not data.runtime.discard_grant_comparison()
    page, view = build_view(data)
    page.select_grant(view.grants[0], data.event)
    page.open_dialog(data.event)
    data.reason.value = "合成理由"
    data.runtime.ctx["other_screen_state"] = marker = object()
    assert data.runtime.discard_grant_comparison()
    assert not data.modal.open and data.reason.value == ""
    assert data.nodes[data.pair._COMPARISON].hidden
    assert page.scope() is None and view.grants == ()
    assert data.runtime.ctx["other_screen_state"] is marker
    assert data.runtime.ctx["managed_grants"] is data.rows
    assert not data.runtime.discard_grant_comparison()


def test_provider_opens_and_closes_only_current_optional_comparison(
    managed_comparison: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """取得した一覧を照合できた場合だけ比較を描画し、通常の一覧に戻せる。"""
    data = managed_comparison

    async def prepared(driver: object, rows: object) -> str:
        assert rows is data.rows
        page = data.pair.ctx["managed_grants_compare"]
        paired = data.groups.paired_grants(rows, data.targets)
        page.comparison.review = data.groups.GrantReview(page.scope(), paired)
        return "ready"

    async def flow() -> None:
        mocked_run = AsyncMock(side_effect=lambda *args, **kwargs: None)
        monkeypatch.setattr(data.pair, "run", mocked_run)
        monkeypatch.setattr(data.actions.ManagedGrantComparison, "open", prepared)
        await data.pair._open(data.rows.copy())
        assert "managed_grants_compare" not in data.pair.ctx
        await data.pair._open(data.rows)
        page = data.pair.ctx["managed_grants_compare"]
        assert page.comparison.review is not None
        await data.pair._open_and_focus(data.rows, data.event.currentTarget)
        data.nodes[data.pair._HEADING].focus.assert_called_once()
        data.pair.ctx["busy"] = True
        data.pair._close_comparison(page, data.event)
        assert data.pair.ctx["managed_grants_compare"] is page
        data.pair.ctx["busy"] = False
        data.pair._close_comparison(page, data.event)
        assert "managed_grants_compare" not in data.pair.ctx
        assert "managed-grants-open-comparison" in elements(render(data.legacy.grants_view)[1])
        data.pair.ctx["me"] = provider(leads=["team"])
        await data.pair._open_and_focus(data.rows, data.event.currentTarget)
        data.nodes[data.pair._HEADING].focus.assert_called_once()

    asyncio.run(flow())


@pytest.mark.parametrize(
    "result",
    (
        pytest.param("fallback", marks=pytest.mark.case_detail("照合対象がない場合は元の一覧に戻る。")),
        pytest.param(
            "stale", marks=pytest.mark.case_detail("権限の読み直しが必要なら元の一覧から操作しない。")
        ),
    ),
)
def test_provider_comparison_falls_back_without_an_old_selection(
    managed_comparison: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, result: str
) -> None:
    """比較の準備段階で取得できない場合は、何も選ばず結果も作らない。"""
    data = managed_comparison
    monkeypatch.setattr(data.actions.ManagedGrantComparison, "open", AsyncMock(return_value=result))
    asyncio.run(data.pair._open(data.rows))
    assert "managed_grants_compare" not in data.pair.ctx
    if result == "fallback":
        assert data.pair.ctx["managed_grants"] is data.rows
        assert "通常の一覧" in data.pair.ctx["message"]
    else:
        assert "managed_grants" not in data.pair.ctx
        assert data.pair.ctx["managed_grants_needs_read"]


def test_provider_late_return_does_not_repaint_or_move_focus_in_another_view(
    managed_comparison: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """確認後に画面を離れていた場合は別画面に結果もフォーカスも送り込まない。"""
    data = managed_comparison
    page, view = build_view(data)
    page.select_grant(view.grants[0], data.event)
    page.open_dialog(data.event)
    dialog = page.dialog
    assert dialog is not None

    async def late(*args: object) -> object:
        data.window.location.hash = "#/catalog"
        data.runtime.discard_grant_comparison()
        return data.actions.ReviewResult("confirmed", [data.rows[1]])

    monkeypatch.setattr(page.comparison, "confirm", late)

    async def flow() -> None:
        await page.confirm(dialog, "合成理由")
        assert data.pair.ctx["managed_grants"] is data.rows
        data.nodes[data.pair._RECEIPT].focus.assert_not_called()
        assert not data.modal.open

    asyncio.run(flow())


def test_provider_confirmation_focuses_result_or_explicit_reload(
    managed_comparison: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """確認後は同じ表示の結果を読み上げ、必要なときだけ再読ボタンへ戻す。"""
    data = managed_comparison
    page, view = build_view(data)
    page.select_grant(view.grants[0], data.event)
    page.open_dialog(data.event)
    dialog = page.dialog
    assert dialog is not None
    mocked_run = AsyncMock()
    monkeypatch.setattr(data.pair, "run", mocked_run)
    asyncio.run(page.confirm_and_focus(dialog, "合成理由"))
    data.nodes[data.pair._RECEIPT].focus.assert_called_once()
    data.runtime.discard_grant_comparison()
    data.pair.ctx["managed_grants_focus_return"] = page
    asyncio.run(page.confirm_and_focus(dialog, "合成理由"))
    data.nodes["managed-grants-reload"].focus.assert_called_once()
    assert "managed_grants_focus_return" not in data.pair.ctx
    asyncio.run(page.confirm_and_focus(dialog, "合成理由"))
    data.nodes["managed-grants-reload"].focus.assert_called_once()
    data.nodes[data.pair._RECEIPT].focus.assert_called_once()
