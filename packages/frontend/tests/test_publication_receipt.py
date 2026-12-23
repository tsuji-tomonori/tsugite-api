"""最終承認の応答と読み直した公開版が一致するときだけ受領通知を作る。"""

import asyncio
from collections.abc import Callable
from copy import deepcopy
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

Module = Callable[[str], ModuleType]
ASSET: dict[str, Any] = {
    "id": "stock",
    "owner": "supply",
    "name": "入出庫予定",
    "environments": ["sandbox"],
    "revision": 7,
    "published": False,
    "releases": [],
    "spec": {"info": {"version": "1.0.0"}, "openapi": "3.1.0"},
}
DECISION: dict[str, Any] = {
    "id": "stock",
    "owner": "supply",
    "name": "入出庫予定",
    "environments": ["sandbox"],
    "revision": 8,
    "published": True,
    "publication_stage": None,
}
RELEASED: dict[str, Any] = {
    **DECISION,
    "spec": ASSET["spec"],
    "releases": [{"number": 1, "api_version": "1.0.0", "openapi": "3.1.0"}],
}
LOCATION = "#/tasks/REV-test/publication/stock"


def prepared(module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """既存の一覧から本人が保存前の資料を開いた状態を作る。"""
    monkeypatch.setattr(module.window, "location", SimpleNamespace(hash=LOCATION), raising=False)
    monkeypatch.setattr(module, "route", lambda: LOCATION.removeprefix("#/"))
    monkeypatch.setattr(module.client, "store", SimpleNamespace(getItem=lambda _: "browser-session"))
    module.ctx.update(
        config={"demo": False},
        me={"subject": "administrator", "admin": True, "projects": []},
        board={"review_asset": deepcopy(ASSET), "anchor": ("card", 0, 0), "selected": object()},
        navigation_read_generation=object(),
    )


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("good", marks=pytest.mark.case_detail("一覧からの同じ初回申請に限る")),
        pytest.param("reject", marks=pytest.mark.case_detail("却下で成功を表示しない")),
        pytest.param("inbox", marks=pytest.mark.case_detail("商品詳細では一時受領票を作らない")),
        pytest.param("demo", marks=pytest.mark.case_detail("デモで接続成功を表示しない")),
        pytest.param("config", marks=pytest.mark.case_detail("環境不明で成功を表示しない")),
        pytest.param("other-route", marks=pytest.mark.case_detail("別の画面で受領票を作らない")),
        pytest.param("anonymous", marks=pytest.mark.case_detail("本人が不明なら表示しない")),
        pytest.param("session", marks=pytest.mark.case_detail("セッションがなければ表示しない")),
        pytest.param("shared", marks=pytest.mark.case_detail("一覧から選んだ経路がなければ表示しない")),
        pytest.param("unselected", marks=pytest.mark.case_detail("選択済みの審査でなければ表示しない")),
        pytest.param("other-asset", marks=pytest.mark.case_detail("資料が別の商品なら表示しない")),
        pytest.param("ill-revision", marks=pytest.mark.case_detail("改訂が型不正なら表示しない")),
        pytest.param("old", marks=pytest.mark.case_detail("別改訂の資料で成功を表示しない")),
        pytest.param("published", marks=pytest.mark.case_detail("すでに掲載中なら表示しない")),
        pytest.param("old-release", marks=pytest.mark.case_detail("既刊版の再公開は初回表示と混ぜない")),
        pytest.param("no-board", marks=pytest.mark.case_detail("資料がないときに成功を推測しない")),
    ],
)
def test_receipt_starts_only_for_initial_selected_review(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """公開審査の資料とする前に、動作・画面・版・閲覧者の条件をすべて満たす。"""
    m = portal_module("actions.publication_receipt")
    prepared(m, monkeypatch)
    source = m.ctx["board"]["review_asset"]
    asset = deepcopy(ASSET)
    approved, field = True, "reason-publication-stock-0"
    if case == "reject":
        approved = False
    elif case == "inbox":
        field = "publication-reason"
    elif case == "demo":
        m.ctx["config"]["demo"] = True
    elif case == "config":
        m.ctx["config"] = None
    elif case == "other-route":
        monkeypatch.setattr(m, "route", lambda: "home")
    elif case == "anonymous":
        m.ctx["me"] = None
    elif case == "session":
        monkeypatch.setattr(m.client.store, "getItem", lambda _: None)
    elif case == "shared":
        m.ctx["board"].pop("anchor")
    elif case == "unselected":
        m.ctx["board"].pop("selected")
    elif case == "other-asset":
        source["id"] = "other"
    elif case == "ill-revision":
        asset["revision"] = "7"
    elif case == "old":
        source["revision"] = 6
    elif case == "published":
        source["published"] = True
    elif case == "old-release":
        source["releases"] = [{}]
    elif case == "no-board":
        m.ctx["board"] = None
    assert (m.first_publication(asset, approved, field) is not None) == (case == "good"), (
        "[publication-receipt-eligible-only]"
    )


@pytest.mark.parametrize(
    ("case", "reads"),
    [
        pytest.param("good", 1, marks=pytest.mark.case_detail("同じ応答と第1版を表示する")),
        pytest.param("pending", 0, marks=pytest.mark.case_detail("中間承認で成功を表示しない")),
        pytest.param(
            "missing-trace", 0, marks=pytest.mark.case_detail("リクエストIDなしなら表示しない")
        ),
        pytest.param("other-decision", 0, marks=pytest.mark.case_detail("応答名義が違えば表示しない")),
        pytest.param("revision", 0, marks=pytest.mark.case_detail("同じ改訂を古い応答として拒否する")),
        pytest.param(
            "stage", 0, marks=pytest.mark.case_detail("掲載済みでも審査段階が残れば表示しない")
        ),
        pytest.param(
            "location", 0, marks=pytest.mark.case_detail("別タスクへ移動した状態で読み取らない")
        ),
        pytest.param(
            "token", 0, marks=pytest.mark.case_detail("同じ本人の再ログイン前の結果を表示しない")
        ),
        pytest.param("board", 0, marks=pytest.mark.case_detail("後着の応答を別の一覧に混ぜない")),
        pytest.param("generation", 0, marks=pytest.mark.case_detail("再読込前の審査結果を表示しない")),
        pytest.param("forbidden", 1, marks=pytest.mark.case_detail("資料が権限外なら表示しない")),
        pytest.param(
            "changed-viewer", 1, marks=pytest.mark.case_detail("読取中の権限変更後は表示しない")
        ),
        pytest.param("read-asset", 1, marks=pytest.mark.case_detail("読取商品の名義が違えば表示しない")),
        pytest.param(
            "read-status", 1, marks=pytest.mark.case_detail("読取で未掲載に変われば表示しない")
        ),
        pytest.param("read-version", 1, marks=pytest.mark.case_detail("読取商品が別改訂なら表示しない")),
        pytest.param(
            "read-spec", 1, marks=pytest.mark.case_detail("同じ版名でも仕様が違えば表示しない")
        ),
        pytest.param("no-release", 1, marks=pytest.mark.case_detail("履歴のない成功は表示しない")),
        pytest.param(
            "multiple-releases", 1, marks=pytest.mark.case_detail("複数版は初回表示に使わない")
        ),
        pytest.param("previous-release", 1, marks=pytest.mark.case_detail("第1版でなければ表示しない")),
        pytest.param(
            "invalid-openapi", 1, marks=pytest.mark.case_detail("定義の版と履歴が違えば表示しない")
        ),
        pytest.param(
            "release-version", 1, marks=pytest.mark.case_detail("履歴のAPI版が違えば表示しない")
        ),
    ],
)
def test_receipt_requires_correlated_publish_and_readback(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, case: str, reads: int
) -> None:
    """リクエストIDと同じ対象・改訂・仕様の初回掲載だけに成功の表示を認める。"""
    m = portal_module("actions.publication_receipt")
    prepared(m, monkeypatch)
    review = m.first_publication(deepcopy(ASSET), True, "reason-publication-stock-0")
    assert review
    result, readback, trace = deepcopy(DECISION), deepcopy(RELEASED), "decision-request"
    if case == "pending":
        result["published"] = False
    elif case == "missing-trace":
        trace = ""
    elif case == "other-decision":
        result["owner"] = "other"
    elif case == "revision":
        result["revision"] = 7
    elif case == "stage":
        result["publication_stage"] = "admin"
    elif case == "location":
        m.window.location.hash = "#/tasks/other"
    elif case == "token":
        m.client.store.getItem = lambda _: "different-browser-session"
    elif case == "board":
        m.ctx["board"] = {}
    elif case == "generation":
        m.ctx["navigation_read_generation"] = object()
    elif case == "read-asset":
        readback["id"] = "other"
    elif case == "read-status":
        readback["published"] = False
    elif case == "read-version":
        readback["revision"] = 9
    elif case == "read-spec":
        readback["spec"]["paths"] = {"/changed": {}}
    elif case == "no-release":
        readback["releases"] = []
    elif case == "multiple-releases":
        readback["releases"] = [*readback["releases"], {"number": 2}]
    elif case == "previous-release":
        readback["releases"][0]["number"] = 2
    elif case == "invalid-openapi":
        readback["releases"][0]["openapi"] = "3.0.3"
    elif case == "release-version":
        readback["releases"][0]["api_version"] = "1.0.1"

    async def asset(_key: str) -> dict[str, Any]:
        if case == "forbidden":
            raise m.client.ResponseError("権限なし", status=403)
        if case == "changed-viewer":
            m.ctx["me"]["admin"] = False
        return readback

    reader = AsyncMock(side_effect=asset)
    monkeypatch.setattr(m.products, "asset", reader)
    info = asyncio.run(m.publication_message(review, (result, trace), "同じ製品の公開を確認"))
    assert reader.await_count == reads
    if reads:
        reader.assert_awaited_once_with("stock")
    if case == "good":
        assert info == (
            "入出庫予定：公開版 1.0.0（第1版）を掲載しました。"
            "公開時の接続確認：成功。判断理由：同じ製品の公開を確認。リクエストID：decision-request"
        )
    else:
        assert info == "", "[publication-receipt-reject-mismatch]"


def test_decision_records_only_the_post_response_trace(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """公開判断の応答ヘッダーだけが受領票のリクエストIDになる。"""
    products = portal_module("apis.products")
    api = products.client
    reply = SimpleNamespace(
        ok=True,
        status=200,
        json=AsyncMock(return_value=deepcopy(DECISION)),
        headers={"x-request-id": "decision-post"},
    )
    request = AsyncMock(return_value=reply)
    monkeypatch.setattr(api, "pyfetch", request)
    monkeypatch.setattr(api, "store", SimpleNamespace(getItem=lambda _: None))
    monkeypatch.setattr(api, "screen_headers", Mock(return_value={}))
    listing, trace = asyncio.run(
        products.decide_publication_for_receipt("stock", {"revision": 7, "approved": True})
    )
    assert listing == DECISION and trace == "decision-post"
    assert request.call_args.args == ("/api/apis/stock/publication-decisions",)
    assert request.call_args.kwargs["method"] == "POST"
    reply.headers = {}
    _, trace = asyncio.run(
        products.decide_publication_for_receipt("stock", {"revision": 7, "approved": True})
    )
    assert trace == ""


@pytest.mark.parametrize(
    ("case", "visible"),
    [
        pytest.param(
            "same", True, marks=pytest.mark.case_detail("元の本人の操作直後に一度だけ表示する")
        ),
        pytest.param(
            "changed-access", False, marks=pytest.mark.case_detail("戻る間の再ログイン後には表示しない")
        ),
        pytest.param(
            "changed-person", False, marks=pytest.mark.case_detail("本人の審査権限が変われば表示しない")
        ),
        pytest.param(
            "changed-location", False, marks=pytest.mark.case_detail("帰る前に画面を変えたら保存しない")
        ),
        pytest.param(
            "no-message", False, marks=pytest.mark.case_detail("確認できた結果がなければ保存しない")
        ),
        pytest.param(
            "no-board", False, marks=pytest.mark.case_detail("一覧の再取得に失敗したら保存しない")
        ),
    ],
)
def test_return_to_board_shows_receipt_once_to_original_session(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, case: str, visible: bool
) -> None:
    """一覧へ戻るまでにセッションが変わったら以前の通知を消し、再使用しない。"""
    m = portal_module("actions.publication_receipt")
    prepared(m, monkeypatch)
    review = m.first_publication(ASSET, True, "reason-publication-stock-0")
    assert review
    if case == "changed-location":
        m.window.location.hash = "#/tasks/another"
    if case == "no-board":
        m.ctx["board"] = None
    text = "" if case == "no-message" else "確定した第1版"
    m.queue_publication_notice(review, text)
    board = m.ctx["board"] or {}
    if case == "changed-access":
        m.client.store.getItem = lambda _: "signed-in-again"
    if case == "changed-person":
        m.ctx["me"]["admin"] = False
    m.window.location.hash = "#/tasks"
    m.show_publication_notice(board)
    assert (m.ctx["message"] == "確定した第1版") is visible
    assert "publication_notice" not in board
    m.ctx["message"] = ""
    m.show_publication_notice(board)
    assert m.ctx["message"] == ""
