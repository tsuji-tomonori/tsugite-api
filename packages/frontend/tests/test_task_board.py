"""担当者ごとのタスク列とドラッグ操作の境界を検証する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import render


def test_task_board_scopes_and_pages(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """自分の問い合わせと運営あてを分け、完了した利用申請を要対応列から除く。"""
    actions = portal_module("actions.task_board")
    view = portal_module("components.task_board")
    ctx = view.ctx
    ctx["me"] = {"admin": False}
    grant = dict(
        id="grant",
        asset_name="在庫情報",
        environment="sandbox",
        project="販売",
        status="pending",
        reason="照会",
    )
    inquiry = dict(inquiry_id="question", question="開始日", answer=None)
    answered = dict(inquiry_id="answered", question="終了日", answer="月末です")
    request_list = AsyncMock(return_value=[grant, {**grant, "status": "approved"}])
    inquiries = AsyncMock(
        side_effect=[
            {"unanswered": [inquiry], "answered": [answered]},
            {"unanswered": [inquiry] * 21, "answered": [answered]},
        ]
    )
    monkeypatch.setattr(actions.access, "request_list", request_list)
    monkeypatch.setattr(actions.products, "publication_requests", AsyncMock(return_value=[]))
    monkeypatch.setattr(actions.messages, "inquiry_board", inquiries)
    monkeypatch.setattr(actions.messages, "task_reviews", AsyncMock(return_value=[]))
    asyncio.run(actions.load_board("tasks"))
    request_list.assert_awaited_once_with(True)
    inquiries.assert_awaited_once_with(False, 0, 0, 0, 0, 0)
    dom = render(view.task_board)[1]
    lanes = {el.getAttribute("aria-label"): el for el in dom.getElementsByTagName("section")}
    assert len(lanes["要対応"].getElementsByTagName("article")) == 1
    assert "利用承認依頼" in lanes["要対応"].toxml()
    assert "開始日" in lanes["回答待ち"].toxml() and not lanes["回答待ち"].getElementsByTagName(
        "textarea"
    )
    assert "終了日" in lanes["完了"].toxml() and "月末です" not in lanes["完了"].toxml()
    ctx["me"]["admin"] = True
    asyncio.run(actions.board_page("open", 20))
    inquiries.assert_awaited_with(True, 20, 0, 0, 0, 0)
    dom = render(view.task_board)[1]
    assert "回答待ち" not in [
        el.getAttribute("aria-label") for el in dom.getElementsByTagName("section")
    ]
    assert all(label in dom.toxml() for label in ("問い合わせ", "前へ", "次へ"))


def test_drop_submits_only_current_card(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """表示中のカードの移動だけを一度確定し、外部・キャンセル済みの移動は無視する。"""
    view = portal_module("components.task_detail")
    document, event = Mock(), Mock()
    monkeypatch.setattr(view, "document", document)
    event.currentTarget.id = "access-right"
    event.dataTransfer.getData.return_value = "access-right"
    button = document.getElementById.return_value.querySelector.return_value
    view.drag_over(event)
    event.preventDefault.assert_not_called()
    view.drop_task(event)
    button.click.assert_not_called()
    view.drag_start(event)
    view.drag_over(event)
    view.drag_end(event)
    view.drop_task(event)
    button.click.assert_not_called()
    view.drag_start(event)
    view.drop_task(event)
    view.drop_task(event)
    button.click.assert_called_once_with()


def test_board_after_server_rollback(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """旧版では受付順の一ページから二列を作り、権限拒否や通信失敗では旧版の一覧に切り替えない。"""
    messages = portal_module("apis.messages")
    rows = [{"inquiry_id": str(i), "answer": "回答" if i % 2 else None} for i in range(21)]
    old = AsyncMock(side_effect=[rows, rows[20:]])
    monkeypatch.setattr(messages, "inquiries", old)
    snapshot = AsyncMock(side_effect=messages.client.ResponseError("見つかりません", status=404))
    monkeypatch.setattr(messages.client, "request_object", snapshot)
    first = asyncio.run(messages.inquiry_board(False, 0, 0, 0))
    assert first == {"history": rows, "unanswered": rows[:20:2], "answered": rows[1:20:2]}
    second = asyncio.run(messages.inquiry_board(False, 0, 0, 20))
    assert second == {"history": rows[20:], "unanswered": rows[20:], "answered": []}
    old.assert_awaited_with({"incoming": "false", "offset": 20})
    for status in (403, None):
        snapshot.side_effect = messages.client.ResponseError("取得失敗", status=status)
        with pytest.raises(messages.client.ResponseError, match="取得失敗"):
            asyncio.run(messages.inquiry_board(False, 0, 0, 0))
    assert old.await_count == 2


def test_conflict_refresh_and_retry(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """競合後は同じページを読み直し、古い操作や復旧失敗から業務更新を繰り返さない。"""
    actions = portal_module("actions.task_board")
    board = {"offsets": {"review": 20}}
    actions.ctx["board"] = board
    conflict = actions.client.ResponseError("競合", status=409)
    update = AsyncMock(side_effect=conflict)
    refresh = AsyncMock(side_effect=actions.client.ResponseError("取得失敗"))
    monkeypatch.setattr(actions, "fetch_board", refresh)
    asyncio.run(actions.process_card(board, update))
    refresh.assert_awaited_once_with({"review": 20})
    assert "board" not in actions.ctx and "再読み込み" in actions.ctx["message"]
    asyncio.run(actions.process_card(board, update))
    update.assert_awaited_once()
    actions.ctx["board"] = board
    update.side_effect = actions.client.ResponseError("通信失敗")
    with pytest.raises(actions.client.ResponseError, match="通信失敗"):
        asyncio.run(actions.process_card(board, update))
    assert actions.ctx["board"] is board


def test_assigned_review_scope(portal_module: Callable[[str], ModuleType]) -> None:
    """全件・自分の担当・指定プロジェクトで個人宛てと他人宛ての段階を区別する。"""
    view = portal_module("components.task_board")
    view.ctx["me"] = {"admin": False, "subject": "me"}
    base = dict(id="item", name="在庫", publication_stage="provider", revision=3)
    board: dict[str, Any] = dict(
        grants=[],
        unanswered=[],
        answered=[],
        reviews=[],
        offsets={},
        publications=[
            {
                **base,
                "tasks": [
                    dict(node=0, reviewer="provider", project="all", subject="peer", label="同僚"),
                    dict(node=1, reviewer="person/me", project=""),
                    dict(node=2, reviewer="member/supply", project="supply", subject="me", label="本人"),
                ],
            }
        ],
    )
    view.ctx["board"] = board

    def cards(scope: str) -> list[str]:
        board["scope"] = scope
        return [el.toxml() for el in render(view.task_board)[1].getElementsByTagName("article")]

    all_rows = cards("all")
    assert len(all_rows) == 3
    assert all("提供元" not in card and "設定環境" not in card for card in all_rows)
    board["publications"][0]["environments"] = ["sandbox"]
    assert all("設定環境 検証" in card and "提供元" not in card for card in cards("all"))
    board["publications"][0]["owner"] = "supply"
    assert all("提供元 supply ／ 設定環境 検証" in card for card in cards("all"))
    assert len(cards("mine")) == 2 and not any("同僚" in card for card in cards("mine"))
    (peer,) = cards("project/all")
    assert "担当者を変更" not in peer and "第1段階 · 同僚" in peer
    assert len(cards("project/supply")) == 1
    asyncio.run(view.show_lane("担当中"))
    (mine,) = cards("mine")
    assert "第3段階 · 自分の担当" in mine
    asyncio.run(view.show_lane("要対応"))
    (direct,) = cards("mine")
    assert "第2段階 · 自分の担当" in direct
    asyncio.run(view.show_lane("すべて"))
    cards("project/supply")
    row = board["publications"][0]
    actions = portal_module("actions.task_board")
    asyncio.run(actions.select_task(view.review_detail, row, True, row["tasks"][0]))
    detail = render(view.task_board)[1].toxml()
    assert "同僚" in detail and "担当者を変更" in detail and "この段階を承認" not in detail
    asyncio.run(actions.select_task())
    assert board["scope"] == "project/supply" and "selected" not in board
    asyncio.run(actions.select_task(view.review_detail, row, True, row["tasks"][2]))
    detail = render(view.task_board)[1].toxml()
    assert "自分の担当" in detail and "この段階を承認" in detail


def test_same_name_request_cards(portal_module: Callable[[str], ModuleType]) -> None:
    """商品名が同じ利用申請でも一覧で申請元と環境を読み分け、受付番号は詳細で確認する。"""
    view = portal_module("components.task_board")
    view.ctx["me"] = {"admin": False, "known_project_labels": {"sales": "営業部"}}
    base = dict(asset_name="在庫", project="sales", environment="sandbox")
    view.ctx["board"] = dict(
        grants=[dict(base, id="984d1cc0"), dict(base, id="902ebe40", environment="production")],
        unanswered=[],
        awaiting=[],
        completed=[],
        awaiting_count=0,
        reviews=[],
        offsets={},
        publications=[],
    )
    cards = render(view.task_board)[1].getElementsByTagName("article")
    assert len(cards) == 2
    for card, expected in zip(
        cards,
        ("営業部 ／ 検証", "営業部 ／ 本番"),
        strict=True,
    ):
        html = card.toxml()
        assert html.index("申請元 " + expected) < html.index("在庫")
        assert "受付番号" not in html


def test_empty_board_and_intermediate_history(portal_module: Callable[[str], ModuleType]) -> None:
    """未読み込み時に復旧操作を示し、無効な絞り込みでも途中判断と旧履歴を表示する。"""
    view = portal_module("components.task_board")
    view.ctx.pop("board", None)
    assert "再読み込み" in render(view.task_board)[1].toxml()

    view.ctx["me"] = {"admin": False, "subject": "me"}
    view.ctx["board"] = dict(
        scope="project/removed",
        grants=[],
        publications=[],
        unanswered=[],
        awaiting=[],
        completed=[],
        awaiting_count=0,
        reviews=[{"action": "access.approve", "name": "在庫", "final": False}],
        history=[{}] * 21,
        offsets={},
    )
    html = render(view.task_board)[1].toxml()
    assert "途中段階の判断履歴" in html
    assert "問い合わせ　1ページ" in html and "次へ" in html


def test_board_history_tickets(portal_module: Callable[[str], ModuleType]) -> None:
    """確認待ち・完了・途中判断と旧版履歴をそれぞれ選べるチケットとして表示する。"""
    view = portal_module("components.task_board")
    view.ctx["me"] = {"admin": False, "subject": "me"}
    inquiry = {
        "inquiry_id": "waiting",
        "question": "利用開始日",
        "answer": "本日です",
        "awaiting_confirmation": True,
    }
    completed = {
        "inquiry_id": "completed",
        "question": "利用終了日",
        "answer": "月末です",
        "awaiting_confirmation": False,
    }
    review = {
        "at": "2026-12-01T00:00:00+00:00",
        "name": "在庫",
        "action": "publication.approve",
        "detail": "仕様を確認",
        "project": "supply",
        "environment": "sandbox",
    }
    view.ctx["board"] = {
        "scope": "project/unknown",
        "offsets": {"history": 20},
        "grants": [],
        "publications": [],
        "unanswered": [],
        "answered": [inquiry, completed],
        "reviews": [{**review, "final": True}, {**review, "final": False}],
        "history": [completed] * 21,
    }

    dom = render(view.task_board)[1].toxml()

    assert all(
        label in dom
        for label in (
            "利用者確認待ち",
            "利用終了日",
            "途中段階の判断履歴",
            "前へ",
            "次へ",
        )
    )

    view.ctx["board"]["lane"] = "判断履歴"
    history = render(view.task_board)[1]
    cards = history.getElementsByTagName("article")
    assert [card.getAttribute("id") for card in cards] == ["review-0", "step-1"], "[task-history-both]"
    assert "利用終了日" not in history.toxml()


def test_task_detail_history(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> None:
    """戻る・進むを繰り返しても同じページ、絞り込み、カードの画面内位置を維持する。"""
    actions = portal_module("actions.task_board")
    screen = portal_module("routing.screen_registry").resolve("tasks")
    board = {"offsets": {"completed": 20}, "scope": "mine"}
    actions.ctx["board"] = board
    window, document = Mock(), Mock()
    monkeypatch.setattr(actions, "window", window)
    monkeypatch.setattr(actions, "document", document)
    window.location.hash = "#/tasks"
    window.scrollY = 640
    button = document.getElementById.return_value
    button.getBoundingClientRect.return_value.top = 175
    detail = Mock()
    path = "#/tasks/INQ-1"
    asyncio.run(actions.open_ticket("inquiry-1", path, "質問", detail, 3))
    window.history.pushState.assert_called_once_with("ticket-inquiry-1", "", path)
    asyncio.run(actions.select_task())
    window.history.back.assert_called_once_with()

    async def traverse() -> None:
        window.history.state = None
        window.location.hash = "#/tasks"
        button.getBoundingClientRect.return_value.top = 190
        assert screen.restore_history()
        await asyncio.sleep(0)
        assert "selected" not in board
        assert board["scope"] == "mine" and board["offsets"] == {"completed": 20}
        document.getElementById.assert_called_with("ticket-inquiry-1")
        button.focus.assert_called_once_with()
        window.scrollBy.assert_called_once_with(0, 15)
        request.node.user_properties.append(
            (
                "observation",
                f"復元した絞り込み {board['scope']}、列の開始位置 {board['offsets']}、"
                f"カードのスクロール補正 {window.scrollBy.call_args.args[1]}px",
            )
        )
        window.location.hash = path
        window.history.state = "ticket-inquiry-1"
        assert screen.restore_history()
        assert board["selected"] == (detail, (3,))

    asyncio.run(traverse())


@pytest.mark.parametrize(
    ("subject", "target", "loaded", "history_state", "recovered", "expired", "expected"),
    [
        pytest.param(
            "leader",
            "#/tasks",
            "#/tasks/key",
            None,
            True,
            False,
            True,
            id="same-return",
            marks=pytest.mark.case_detail("同じ利用者が元の一覧へ戻る場合だけ通知を保持する。"),
        ),
        pytest.param(
            "other",
            "#/tasks",
            "#/tasks/key",
            None,
            True,
            False,
            False,
            id="other-subject",
            marks=pytest.mark.case_detail("閲覧者が変わった場合に通知を破棄する。"),
        ),
        pytest.param(
            "leader",
            "#/tasks?scope=actionable",
            "#/tasks/key",
            None,
            True,
            False,
            False,
            id="different-list",
            marks=pytest.mark.case_detail("異なる絞り込みへ移動した場合に通知を破棄する。"),
        ),
        pytest.param(
            "leader",
            "#/tasks",
            "#/tasks/other",
            None,
            True,
            False,
            False,
            id="different-detail",
            marks=pytest.mark.case_detail("異なる詳細から戻った場合に通知を破棄する。"),
        ),
        pytest.param(
            "leader",
            "#/tasks",
            "#/tasks/key",
            "other",
            True,
            False,
            False,
            id="different-state",
            marks=pytest.mark.case_detail("選択中の別タスクの履歴には通知を出さない。"),
        ),
        pytest.param(
            "leader",
            "#/tasks",
            "#/tasks/key",
            None,
            False,
            False,
            False,
            id="ordinary-notice",
            marks=pytest.mark.case_detail("更新競合以外の通知を引き継がない。"),
        ),
        pytest.param(
            "leader",
            "#/tasks",
            "#/tasks/key",
            None,
            True,
            True,
            False,
            id="same-subject-after-expiration",
            marks=pytest.mark.case_detail("失効後に同じ利用者で入り直しても、前の通知を表示しない。"),
        ),
    ],
)
def test_role_change_discards_board_but_keeps_same_return_conflict_notice(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    subject: str,
    target: str,
    loaded: str,
    history_state: str | None,
    recovered: bool,
    expired: bool,
    expected: bool,
) -> None:
    """役割の変わった古い一覧を捨て、本人の同じ復帰だけに再取得通知を一度引き継ぐ。"""
    actions = portal_module("actions.task_board")
    message = "承認できません　最新のタスクを表示しました。"
    actions.ctx.update(me={"subject": subject, "leads": []}, loaded_hash=loaded, message="", error=False)
    actions.ctx["board"] = {
        "anchor": ("key", 20, 100),
        "share_path": "#/tasks/key",
        "list_hash": "#/tasks",
        "confirmed_viewer": {"subject": "leader", "leads": ["review"]},
        "selected": ("prior detail", ()),
        "grants": ["prior row"],
        "return_notice": (message, True),
        "recovered_conflict": recovered,
    }
    window = Mock()
    window.location.hash = target
    window.history.state = history_state
    monkeypatch.setattr(actions, "window", window)
    if expired:
        portal_module("runtime.portal_ui").expire_session(None)
        assert actions.ctx["me"] is None
        actions.ctx["me"] = {"subject": subject, "leads": []}
    assert not actions.restore_board_history()
    assert "board" not in actions.ctx
    assert actions.ctx["message"] == (message if expected else ""), "[review-role-return-notice]"
    assert actions.ctx["error"] is expected
    actions.ctx.update(message="", error=False)
    assert not actions.restore_board_history()
    assert not actions.ctx["message"]


def test_conflict_notice_on_return(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """競合から再取得した一覧に履歴が戻るときだけ、更新結果の通知を復元する。"""
    actions = portal_module("actions.task_board")
    board = {"offsets": {"completed": 20}, "scope": "mine", "anchor": ("grant", 25, 300)}
    actions.ctx["board"] = board
    window = Mock()
    window.history.state = None
    window.location.hash = "#/tasks"
    actions.ctx["loaded_hash"] = "#/tasks"
    monkeypatch.setattr(actions, "window", window)
    document = Mock()
    document.getElementById.return_value = None
    monkeypatch.setattr(actions, "document", document)

    async def refresh(offsets: dict[str, int]) -> None:
        actions.ctx["board"] = {"offsets": offsets}

    async def retry() -> None:
        monkeypatch.setattr(actions, "fetch_board", refresh)
        conflict = actions.client.ResponseError("競合", status=409)
        await actions.process_card(board, AsyncMock(side_effect=conflict))
        window.history.back.assert_called_once_with()
        for expected in ("競合　最新のタスクを表示しました。", ""):
            actions.ctx.update(message="", error=False)
            assert actions.restore_board_history()
            await asyncio.sleep(0)
            assert actions.ctx["message"] == expected, "[review-same-role-return-notice]"
            assert actions.ctx["error"] == bool(expected)
        assert actions.ctx["board"]["scope"] == "mine"
        assert actions.ctx["board"]["offsets"] == {"completed": 20}
        window.scrollTo.assert_called_with(0, 300)

    asyncio.run(retry())


def test_shared_task_clipboard(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """共有文面にはキーと件名と絶対URLを入れ、拒否されたときは手動コピーを案内する。"""
    actions = portal_module("actions.task_board")
    window = Mock()
    monkeypatch.setattr(actions, "window", window)
    window.location.origin, window.location.pathname = "https://portal.example", "/"
    write = AsyncMock()
    window.navigator.clipboard.writeText = write
    path = actions.task_path("REV-abc", "access/a/b")
    assert path == "#/tasks/REV-abc/access/a/b"
    asyncio.run(actions.copy_task(path, "棚卸申請"))
    write.assert_awaited_once_with(f"[REV-abc] 棚卸申請\nhttps://portal.example/{path}")
    write.side_effect = PermissionError
    with pytest.raises(actions.client.InputError, match="コピーできませんでした"):
        asyncio.run(actions.copy_task(path, "棚卸申請"))


def test_shared_task_refresh(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """直接開くたびに一件を再取得し、閲覧できなくなったタスクの表示とコピー操作を消す。"""
    actions = portal_module("actions.task_board")
    view = portal_module("components.task_board")
    actions.ctx["me"] = {"admin": False}
    row = {"inquiry_id": "abc", "question": "開始日", "own": True, "answer": None}
    lookup = AsyncMock(return_value=row)
    monkeypatch.setattr(actions.messages, "shared_task", lookup)
    asyncio.run(actions.load_ticket("tasks/INQ-abc"))
    assert "開始日" in render(view.task_detail_page)[1].toxml()
    lookup.side_effect = actions.client.ResponseError("見つかりません", status=404)
    asyncio.run(actions.load_ticket("tasks/INQ-abc"))
    html = render(view.task_detail_page)[1].toxml()
    assert "閲覧権限" in html and "開始日" not in html and "リンクをコピー" not in html
    lookup.side_effect = actions.client.ResponseError("通信失敗")
    with pytest.raises(actions.client.ResponseError, match="通信失敗"):
        asyncio.run(actions.load_ticket("tasks/INQ-abc"))


def test_awaiting_page_disappears_during_refresh(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """確認待ちが減ると存在する最終ページだけが表示され、完了列の位置を維持する。"""
    actions = portal_module("actions.task_board")
    actions.ctx["me"] = {"admin": False}
    for api, name in (
        (actions.access, "request_list"),
        (actions.products, "publication_requests"),
        (actions.messages, "task_reviews"),
    ):
        monkeypatch.setattr(api, name, AsyncMock(return_value=[]))
    snapshot = AsyncMock(
        side_effect=[
            {"awaiting_count": 21, "awaiting": []},
            {"awaiting_count": 21, "awaiting": [{"inquiry_id": "last"}]},
        ]
    )
    monkeypatch.setattr(actions.messages, "inquiry_board", snapshot)
    asyncio.run(actions.fetch_board({"awaiting": 40, "completed": 20}))
    assert [call.args[-2:] for call in snapshot.await_args_list] == [(40, 20), (20, 20)]
    assert actions.ctx["board"]["awaiting"] == [{"inquiry_id": "last"}]
    assert actions.ctx["board"]["offsets"] == {"awaiting": 20, "completed": 20}


def test_inquiry_detail_controls_follow_state(portal_module: Callable[[str], ModuleType]) -> None:
    """未回答は運営だけが回答でき、回答後は確認待ちの本人だけに完了操作が出る。"""
    view = portal_module("components.task_detail")
    view.ctx["board"] = {"offsets": {}}
    row = {"inquiry_id": "abc", "question": "開始日", "answer": None, "own": True}

    def detail(actionable: bool = False, **changes: Any) -> str:
        return str(render(view.inquiry_detail, row | changes, actionable)[1].toxml())

    assert "運営の回答待ち" in detail()
    html = detail(True)
    assert 'draggable="true"' in html and "回答を送信" in html
    assert "回答を確認して完了" in detail(answer="本日", awaiting_confirmation=True)
    assert "回答を確認して完了" not in detail(answer="本日", awaiting_confirmation=False)
    assert "回答を確認して完了" not in detail(answer="本日", awaiting_confirmation=True, own=False)


def test_assignment_choices_and_direct_reviewer(portal_module: Callable[[str], ModuleType]) -> None:
    """プロジェクト担当の候補と未割当を表示し、個人・役割宛てには変更欄を出さない。"""
    view = portal_module("components.task_detail")
    view.ctx["me"] = {"subject": "viewer"}
    view.ctx["board"] = {"candidates": {"assignee": [{"subject": "reader", "username": "候補者"}]}}
    row = {"id": "grant", "revision": 3}

    def assignment(stage: dict[str, Any]) -> str:
        return str(render(view.assignment_field, row, stage, "access", "assignee")[1].toxml())

    html = assignment({"project": "team", "node": 0})
    assert all(value in html for value in ("未割当", "候補者", "担当を保存"))
    assert "個人宛て　自分の担当" in assignment({"reviewer": "person/viewer"})
    assert "承認先" in assignment({"reviewer": "admin"})


def test_shared_task_refresh_uses_board_only_with_offsets(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """処理中はボードの再取得に委ね、空の共有キーでは他のタスクを取得しない。"""
    actions = portal_module("actions.task_board")
    reload = AsyncMock()
    shared = AsyncMock()
    monkeypatch.setattr(actions, "load_board", reload)
    monkeypatch.setattr(actions.messages, "shared_task", shared)
    actions.ctx["active_board_offsets"] = {}
    asyncio.run(actions.load_ticket("tasks/INQ-1"))
    reload.assert_awaited_once_with("tasks")
    del actions.ctx["active_board_offsets"]
    asyncio.run(actions.load_ticket("tasks/"))
    assert actions.ctx["board"] == {"offsets": {}}
    shared.assert_not_awaited()


def test_task_age_and_empty_lanes(portal_module: Callable[[str], ModuleType]) -> None:
    """日・時間・分単位の経過を区別し、0件の列は選択した場合だけ開く。"""
    from datetime import UTC, datetime, timedelta

    view = portal_module("components.task_board")
    now = datetime.now(UTC)
    for minutes, expected in ((1, "1分前"), (65, "1時間前"), (1445, "1日前")):
        assert view.received((now - timedelta(minutes=minutes)).isoformat()) == expected
    view.ctx["me"] = {"admin": True}
    view.ctx["board"] = dict(grants=[], publications=[], unanswered=[], reviews=[], offsets={})
    assert not render(view.task_board)[1].getElementsByTagName("article")
    assert "data-lane=" not in render(view.task_board)[1].toxml()
    view.ctx["board"]["lane"] = "担当中"
    assert 'data-lane="担当中"' in render(view.task_board)[1].toxml()


def test_review_material_and_current_owner(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """公開審査では閲覧可能な商品だけを受け取り、担当者、未割当、審査待ちを区別する。"""
    actions = portal_module("actions.task_board")
    view = portal_module("components.task_board")
    fetch = AsyncMock(return_value={"id": "sku"})
    monkeypatch.setattr(actions.products, "asset", fetch)
    board: dict[str, Any] = {}
    asyncio.run(actions.review_material(board, "access/123"))
    fetch.assert_not_awaited()
    asyncio.run(actions.review_material(board, "publication/sku"))
    assert board == {"review_asset": {"id": "sku"}}
    for status in (403, 404, 503):
        board = {}
        fetch.side_effect = actions.client.ResponseError("取得失敗", status=status)
        if status == 503:
            with pytest.raises(actions.client.ResponseError):
                asyncio.run(actions.review_material(board, "publication/sku"))
        else:
            asyncio.run(actions.review_material(board, "publication/sku"))
        assert not board
    view.ctx["me"] = {"subject": "one"}
    for stage, expected in (
        ({"subject": "one"}, "自分の担当"),
        ({"reviewer": "person/one"}, "自分の担当"),
        ({"subject": "two", "label": "管理者"}, "管理者"),
        ({"subject": "two"}, "担当者あり"),
        ({"project": "sales"}, "未割当"),
        ({"reviewer": "admin"}, "審査待ち"),
    ):
        assert view.review_owner({"node": 1, **stage}) == "第2段階 · " + expected


def test_actionable_scope_history(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """要対応への切替と解除でURLと一覧を更新し、他の絞り込みでは取得済みの列を保つ。"""
    actions = portal_module("actions.task_board")
    history = Mock()
    monkeypatch.setattr(actions, "window", Mock(history=history))
    fetch = AsyncMock()
    monkeypatch.setattr(actions, "fetch_board", fetch)
    actions.ctx["board"] = {"scope": "all"}
    for index, scope in enumerate(("mine", "actionable", "all")):
        monkeypatch.setattr(actions, "value", lambda field, chosen=scope: chosen)
        asyncio.run(actions.change_review_scope())
        assert actions.ctx["board"]["scope"] == scope
        assert fetch.await_count == index
    assert [call.args[-1] for call in history.replaceState.call_args_list] == [
        "#/tasks?scope=actionable",
        "#/tasks",
    ]
    assert not actions.restore_board_history()


def test_shared_task_opens_matching_detail(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """共有リンクの種類に応じて審査・問い合わせ・履歴の該当レコードだけを表示する。"""
    view = portal_module("components.task_board")
    view.ctx["me"] = {"admin": True}
    for key, row, name, expected in (
        ("INQ-1", {"inquiry_id": "1", "question": "納期", "answer": None}, "inquiry_detail", (True,)),
        ("REV-1", {"name": "承認済み", "action": "approve"}, "history_detail", ()),
        (
            "REV-2",
            {"name": "商品", "tasks": [{"task_id": "2"}]},
            "review_detail",
            (True, {"task_id": "2"}),
        ),
        (
            "REV-3",
            {"asset_name": "利用申請", "tasks": [{"task_id": "3"}]},
            "review_detail",
            (False, {"task_id": "3"}),
        ),
    ):
        show = Mock()
        monkeypatch.setattr(view, name, show)
        view.ctx["board"] = {"remote_task": (key, row)}
        render(view.task_detail_page)
        show.assert_called_once_with(row, *expected)


def test_personal_requests_groups_own_before_shared(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """本人の申請を先に表示し、他の申請者が所属先に取得した利用権を別に示す。"""
    view = portal_module("components.requests")
    view.ctx["me"] = {"subject": "person"}
    own = [{"applicant": "person"}, {"subject": "person"}]
    shared = {"applicant": "other", "subject": "person"}
    view.ctx["rows"] = [own[0], shared, own[1]]
    display = Mock()
    monkeypatch.setattr(view, "rights_page", display)
    _, dom = render(view.personal_requests)
    assert [entry.args for entry in display.call_args_list] == [(False, own), (False, [shared])]
    assert "所属プロジェクトの申請・利用権（1件）" in dom.toxml()
    view.ctx["rows"] = own
    assert "所属プロジェクトの申請・利用権" not in render(view.personal_requests)[1].toxml()


def test_inbox_review_controls_match_current_assignee(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """受信一覧は他人の担当を閲覧だけにし、混合段階では未割当と本人だけを選べる。"""
    inbox = portal_module("components.requests")
    selected: list[list[int]] = []
    original = inbox.btn

    def button(label: str, action: Callable[..., object], *args: Any, **attrs: Any) -> Any:
        if (action, label) in {(inbox.approve_access_stage, "承認"), (inbox.decide, "却下")}:
            selected.append(args[0]["reviewable"])
        return original(label, action, *args, **attrs)

    monkeypatch.setattr(inbox, "btn", button)
    base = {
        "id": "review-1",
        "asset_name": "在庫",
        "project": "finance",
        "environment": "sandbox",
        "status": "pending",
        "reason": "検証",
        "application": {"flow": [{"reviewer": "admin"} for _ in range(3)]},
        "reviewable": [0, 1, 2],
    }

    def assignee(node: int, subject: str | None) -> dict[str, int | str | None]:
        return {"node": node, "subject": subject}

    row = {**base, "tasks": [assignee(0, "colleague"), assignee(1, None), assignee(2, "me")]}

    def draw(data: dict[str, Any]) -> Any:
        return render(lambda: inbox.rights_page(True, [data], subject="me"))[1]

    dom = draw(row)
    options = [op.getAttribute("value") for op in dom.getElementsByTagName("option")]
    assert options == ["1", "2"], "[inbox-available-review-nodes]"
    assert selected == [[1, 2], [1, 2]]
    assert row["reviewable"] == [0, 1, 2]

    for stages in ([assignee(0, "colleague")], [], None, [{"node": 0}], [assignee(0, "")]):
        selected.clear()
        denied = draw({**base, "tasks": stages}).toxml()
        assert "在庫" in denied and "承認待ち" in denied
        assert "判断できる担当段階がありません。" in denied, "[inbox-read-only-assignment]"
        assert "reason-review-1" not in denied and "判断する段階" not in denied
        assert not selected

    legacy = {**base, "application": {}, "reviewable": [], "tasks": [assignee(0, None)]}
    result = draw(legacy).toxml()
    assert "reason-review-1" in result and "判断する段階" not in result
    assert selected == [[], []]
    active = draw({**legacy, "status": "approved", "tasks": []}).toxml()
    assert "権限を取り消す" in active and "reason-review-1" in active


def test_keep_only_confirmed_own_access_review(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """確定した同じIDの最終承認だけを、現在の一覧条件と履歴へ引き継ぐ。"""
    actions = portal_module("actions.task_board")
    window = Mock()
    path = "#/tasks/REV-exact/access/asset/finance/production"
    window.location.hash = path
    window.matchMedia.return_value.matches = True
    monkeypatch.setattr(actions, "window", window)
    detail = Mock()
    row = {"id": "exact", "name": "同名の商品", "action": "approve", "final": True}

    async def exercise() -> None:
        for reply, paired in ((False, True), (True, False), (True, True)):
            window.history.reset_mock()
            window.matchMedia.return_value.matches = paired
            original = {
                "offsets": {"review": 20},
                "selected": (Mock(), ()),
                "anchor": ("access-asset-0", 25, 120),
                "list_hash": "#/tasks?scope=actionable",
                "share_path": path,
                "lane": "要対応",
                "scope": "actionable",
            }
            updated = {
                "offsets": original["offsets"],
                "reviews": [{**row, "id": "other-receipt"}, row],
            }
            actions.ctx.update(
                board=original, me={"subject": "owner", "leads": ["chapter09"]}, message="", error=False
            )

            async def operate() -> bool:
                assert actions.ctx["active_board_view"] == (path, "owner", "要対応", "actionable")
                actions.ctx["board"] = updated
                return reply

            await actions.process_card(original, operate, approved_detail=detail)
            assert "active_board_view" not in actions.ctx
            assert updated["scope"] == "actionable" and updated["lane"] == "要対応"
            if not (reply and paired):
                window.history.back.assert_called_once_with()
                assert "selected" not in updated
                continue
            window.history.back.assert_not_called()
            window.history.replaceState.assert_called_once_with("ticket-review-exact", "", path)
            assert updated["selected"] == (detail, (row,))
            assert updated["anchor"] == ("review-exact", 25, 120)
            window.history.state = "ticket-review-exact"
            actions.ctx["me"] = {"subject": "owner", "leads": ["chapter09"]}
            assert actions.restore_board_history()
            actions.ctx["me"]["leads"].clear()
            assert not actions.restore_board_history() and "board" not in actions.ctx
            actions.ctx.update(board=updated, me={"subject": "another-person", "leads": ["chapter09"]})
            assert not actions.restore_board_history() and "board" not in actions.ctx

    asyncio.run(exercise())


def test_ignore_late_or_unmatched_review_response(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """履歴ページにない完了を同じキーで取得し、役割変更後・別人・別受付・中間判断を表示しない。"""
    actions = portal_module("actions.task_board")
    window = Mock()
    path = "#/tasks/REV-exact/access/asset/finance/production"
    monkeypatch.setattr(actions, "window", window)
    window.matchMedia.return_value.matches = True
    original = {"selected": (Mock(), ()), "anchor": ("pending", 25, 120), "share_path": path}
    correct = {"id": "exact", "name": "本人の判断", "action": "approve", "final": True}

    async def exercise() -> None:
        for boundary in (
            "page",
            "subject",
            "role",
            "reread",
            "wrong",
            "middle",
            "rejected",
            "missing",
            "ok",
        ):
            window.location.hash = path
            window.history.reset_mock()
            updated: dict[str, Any] = {"reviews": []}
            actions.ctx.update(
                board=updated,
                me={"subject": "owner", "leads": ["chapter09"]},
                navigation_read_generation=object(),
            )

            async def delayed(key: str, source: str) -> dict[str, Any]:
                assert (key, source) == ("REV-exact", "")
                match boundary:
                    case "page":
                        window.location.hash = "#/tasks/REV-another"
                    case "subject":
                        actions.ctx["me"] = {"subject": "another-person"}
                    case "role":
                        actions.ctx["me"]["leads"].clear()
                    case "reread":
                        actions.ctx["navigation_read_generation"] = object()
                    case "wrong":
                        return {**correct, "id": "another-receipt"}
                    case "middle":
                        return {**correct, "final": False}
                    case "rejected":
                        return {**correct, "action": "reject"}
                    case "missing":
                        raise actions.client.ResponseError("閲覧できません", status=404)
                return correct

            monkeypatch.setattr(actions.messages, "shared_task", delayed)
            assert await actions.keep_approved_access(original, updated, path, "owner", Mock()) == (
                boundary == "ok"
            )
            if boundary != "ok":
                assert "selected" not in updated
                window.history.replaceState.assert_not_called()

    asyncio.run(exercise())
