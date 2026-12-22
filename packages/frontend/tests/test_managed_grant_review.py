"""共有利用権の比較から選んだ一つだけを、現在の提供範囲で確認して取り消す。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, call

import pytest
from test_managed_grant_group import managed_row, outcome, provider, target


@pytest.fixture
def grouped_ui(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> SimpleNamespace:
    """既存公開APIアダプターを呼ぶ順と返した業務データを合成する。"""
    actions = portal_module("actions.managed_grant_review")
    groups = portal_module("components.managed_grant_group")
    client = portal_module("apis.client")
    rows = [managed_row("widget", "east"), managed_row("widget", "west")]
    targets = [target("widget", "east"), target("widget", "west")]
    requests = AsyncMock(side_effect=[targets, [rows[1]], targets])
    objects = AsyncMock(side_effect=[provider(), provider(), outcome(), provider()])
    old_review = AsyncMock(side_effect=AssertionError("既存の応答処理を経由しない"))
    monkeypatch.setattr(client, "request_object", objects)
    monkeypatch.setattr(client, "request_rows", requests)
    monkeypatch.setattr(portal_module("apis.access"), "review", old_review)
    viewer = SimpleNamespace(scope=groups.provider_scope(provider()))
    data = SimpleNamespace(
        actions=actions,
        groups=groups,
        client=client,
        viewer=viewer,
        rows=rows,
        targets=targets,
        objects=objects,
        requests=requests,
    )
    data.driver = actions.ManagedGrantComparison(lambda: viewer.scope)
    return data


async def open_dialog(data: SimpleNamespace) -> object:
    """合成した提供者が選んだ共有利用権から一つの確認を開く。"""
    assert await data.driver.open(data.rows) == "ready"
    state = data.driver.review
    assert state.select_grant(state.grants[0])
    dialog = state.open()
    assert dialog is not None
    return dialog


def test_grouped_grant_confirms_exact_shared_request_once(grouped_ui: SimpleNamespace) -> None:
    """初回の正規確認から、既存経路と版で一つだけ確定し、同じ右側に結果を持つ。"""

    async def flow() -> None:
        dialog = await open_dialog(grouped_ui)
        assert (await grouped_ui.driver.confirm(dialog, "  ")).status == "ignored"
        result = await grouped_ui.driver.confirm(dialog, "  合成の取消理由  ")
        assert result.status == "confirmed" and result.receipt is not None, (
            "[managed-grant-confirmed-receipt] 照合できた取消の結果を返す"
        )
        assert (await grouped_ui.driver.confirm(dialog, "合成の取消理由")).status == "ignored"

    asyncio.run(flow())
    assert grouped_ui.requests.await_args_list == [
        call("/management-targets"),
        call("/managed-grants"),
        call("/management-targets"),
    ]
    assert grouped_ui.objects.await_args_list == [
        call("/me"),
        call("/me"),
        call(
            "/requests/widget/east/production",
            "POST",
            {"action": "revoke", "revision": 8, "reason": "合成の取消理由"},
        ),
        call("/me"),
    ]
    receipt = grouped_ui.driver.review.receipt
    assert receipt.revoked.id == "widget/east/production"
    assert [row.id for row in receipt.remaining] == ["widget/west/production"]


def test_grouped_grant_declines_old_dialog_and_nonprovider(grouped_ui: SimpleNamespace) -> None:
    """閉じた確認とリーダー兼務では送らず、従来の一覧を書き換えない。"""

    async def flow() -> None:
        dialog = await open_dialog(grouped_ui)
        assert grouped_ui.driver.review.cancel(dialog)
        assert (await grouped_ui.driver.confirm(dialog, "合成理由")).status == "ignored"
        grouped_ui.viewer.scope = grouped_ui.groups.provider_scope(provider(leads=["team"]))
        assert await grouped_ui.driver.open(grouped_ui.rows) == "fallback"
        assert grouped_ui.driver.review is None

    asyncio.run(flow())
    grouped_ui.requests.assert_awaited_once_with("/management-targets")
    grouped_ui.objects.assert_awaited_once_with("/me")
    assert grouped_ui.rows == [managed_row("widget", "east"), managed_row("widget", "west")]


def test_grouped_grant_keeps_ordinary_list_when_auxiliary_read_fails(
    grouped_ui: SimpleNamespace,
) -> None:
    """管理対象の取得失敗を「共有なし」と扱わず、従来の一覧を保つ。"""
    grouped_ui.requests.side_effect = grouped_ui.client.ResponseError("取得できない", status=503)
    assert asyncio.run(grouped_ui.driver.open(grouped_ui.rows)) == "fallback"
    assert grouped_ui.driver.review is None
    grouped_ui.objects.assert_not_awaited()
    assert len(grouped_ui.rows) == 2


def test_grouped_grant_does_not_send_after_provider_scope_changes(
    grouped_ui: SimpleNamespace,
) -> None:
    """確定前に提供範囲が変われば手元の選択を捨て、APIへ送らない。"""

    async def flow() -> None:
        grouped_ui.objects.side_effect = [provider(), provider(owners=["new-owner"])]
        dialog = await open_dialog(grouped_ui)
        result = await grouped_ui.driver.confirm(dialog, "合成理由")
        assert result.status == "stale" and result.rows is None and result.receipt is None
        assert grouped_ui.driver.review is None

    asyncio.run(flow())
    assert grouped_ui.objects.await_args_list == [call("/me"), call("/me")]


@pytest.mark.parametrize(
    "case",
    (
        pytest.param(
            "lost-post",
            id="lost-post",
            marks=pytest.mark.case_detail(
                "送信後に応答が失われても、自動再送や取消済みの表示をしない。"
            ),
        ),
        pytest.param(
            "wrong-post",
            id="wrong-post",
            marks=pytest.mark.case_detail("違う利用権の応答を採用しない。"),
        ),
        pytest.param(
            "still-active",
            id="still-active",
            marks=pytest.mark.case_detail(
                "同じ共有利用権が再取得した一覧に残れば、一時結果を表示しない。"
            ),
        ),
        pytest.param(
            "missing-rows",
            id="missing-rows",
            marks=pytest.mark.case_detail("新しい一覧の読取失敗を空の一覧や取消成功と扱わない。"),
        ),
        pytest.param(
            "missing-targets",
            id="missing-targets",
            marks=pytest.mark.case_detail(
                "新しい対象の確認に失敗した場合は、今回取得できた通常一覧に戻す。"
            ),
        ),
        pytest.param(
            "different-owner",
            id="different-owner",
            marks=pytest.mark.case_detail(
                "最後に提供範囲が変わった場合は、前回の一覧も結果も返さない。"
            ),
        ),
    ),
)
def test_grouped_grant_fails_closed_without_repeating_post(
    grouped_ui: SimpleNamespace, case: str
) -> None:
    """応答・対象・版・権限が再確認できない条件を、成功表示と区別する。"""
    fail = grouped_ui.client.ResponseError("読取不能", status=503)
    reply = {
        "lost-post": fail,
        "wrong-post": outcome(project="west"),
    }.get(case, outcome())
    final_user = provider(owners=["another-owner"]) if case == "different-owner" else provider()
    grouped_ui.objects.side_effect = [provider(), provider(), reply, final_user]
    rows = grouped_ui.rows if case == "still-active" else [grouped_ui.rows[1]]
    grouped_ui.requests.side_effect = [
        grouped_ui.targets,
        fail if case == "missing-rows" else rows,
        fail if case == "missing-targets" else grouped_ui.targets,
    ]

    async def flow() -> None:
        dialog = await open_dialog(grouped_ui)
        result = await grouped_ui.driver.confirm(dialog, "合成理由")
        expected = {"different-owner": "stale", "missing-rows": "refresh-required"}.get(
            case, "unverified"
        )
        assert result.status == expected and result.receipt is None
        assert result.rows == (rows if expected == "unverified" else None)
        assert grouped_ui.driver.review is None
        assert (await grouped_ui.driver.confirm(dialog, "合成理由")).status == "stale"

    asyncio.run(flow())
    assert sum(args[0][0].startswith("/requests/") for args in grouped_ui.objects.await_args_list) == 1


def test_grouped_grant_ignores_pending_duplicate_and_older_view(
    grouped_ui: SimpleNamespace,
) -> None:
    """通信待ちの二重確定も、同じ画面を開き直した後の旧応答も採用しない。"""

    async def flow() -> None:
        sending = asyncio.Event()
        reply = asyncio.Event()

        async def decode(path: str, *args: object) -> object:
            if path == "/me":
                return provider()
            sending.set()
            await reply.wait()
            return outcome()

        grouped_ui.objects.side_effect = decode
        grouped_ui.requests.side_effect = [grouped_ui.targets, grouped_ui.targets]
        dialog = await open_dialog(grouped_ui)
        task = asyncio.create_task(grouped_ui.driver.confirm(dialog, "同じ理由"))
        await sending.wait()
        assert (await grouped_ui.driver.confirm(dialog, "同じ理由")).status == "ignored"
        grouped_ui.driver.invalidate()
        new_dialog = await open_dialog(grouped_ui)
        reply.set()
        prior = await task
        assert prior.status == "stale" and prior.rows is None and prior.receipt is None
        assert grouped_ui.driver.review.cancel(new_dialog)

    asyncio.run(flow())
    assert sum(args[0][0].startswith("/requests/") for args in grouped_ui.objects.await_args_list) == 1
    assert grouped_ui.requests.await_args_list == [call("/management-targets")] * 2


def test_grouped_grant_passes_current_session_expiry_to_existing_handler(
    grouped_ui: SimpleNamespace,
) -> None:
    """現画面で認証が失効したときは通常の失効処理へ伝え、送信しない。"""
    expired = grouped_ui.client.ResponseError("再ログインしてください", status=401)
    grouped_ui.objects.side_effect = [provider(), expired]

    async def flow() -> None:
        dialog = await open_dialog(grouped_ui)
        with pytest.raises(grouped_ui.client.ResponseError) as caught:
            await grouped_ui.driver.confirm(dialog, "合成理由")
        assert caught.value.status == 401
        assert grouped_ui.driver.review is None

    asyncio.run(flow())
    assert grouped_ui.objects.await_args_list == [call("/me"), call("/me")]


@pytest.mark.parametrize(
    ("change", "value"),
    (
        pytest.param(
            "id",
            None,
            id="no-id",
            marks=pytest.mark.case_detail("照合に必要な利用権の識別子が空になっている。"),
        ),
        pytest.param(
            "environment",
            None,
            id="no-env",
            marks=pytest.mark.case_detail("再取得した利用権に対象環境の名前がない。"),
        ),
        pytest.param(
            "revision",
            True,
            id="bad-revision",
            marks=pytest.mark.case_detail("再取得した利用権の版番号が正しい整数でない。"),
        ),
        pytest.param(
            "subject",
            "",
            id="bad-holder",
            marks=pytest.mark.case_detail("再取得結果の個人利用者を一意に特定できない。"),
        ),
    ),
)
def test_grouped_grant_does_not_show_receipt_with_invalid_refresh(
    grouped_ui: SimpleNamespace, change: str, value: object
) -> None:
    """更新後の一覧が正しい形式でなければ結果を出さず、再取得だけを案内する。"""
    malformed = {**grouped_ui.rows[1], change: value}
    grouped_ui.requests.side_effect = [grouped_ui.targets, [malformed]]

    async def flow() -> None:
        dialog = await open_dialog(grouped_ui)
        result = await grouped_ui.driver.confirm(dialog, "照合")
        assert result.status == "refresh-required" and result.rows is None and result.receipt is None
        assert grouped_ui.driver.review is None

    asyncio.run(flow())
    assert [args[0][0] for args in grouped_ui.requests.await_args_list] == [
        "/management-targets",
        "/managed-grants",
    ]


def test_grouped_grant_skips_write_when_current_profile_cannot_be_read(
    grouped_ui: SimpleNamespace,
) -> None:
    """確定前に提供者情報を読み直せない場合は取消を送らず、状態を破棄する。"""
    unavailable = grouped_ui.client.ResponseError("取得できない", status=503)
    grouped_ui.objects.side_effect = [provider(), unavailable]

    async def flow() -> None:
        dialog = await open_dialog(grouped_ui)
        result = await grouped_ui.driver.confirm(dialog, "照合")
        assert result.status == "not-sent" and result.rows is None and result.receipt is None
        assert grouped_ui.driver.review is None

    asyncio.run(flow())
    assert grouped_ui.objects.await_args_list == [call("/me"), call("/me")]


@pytest.mark.parametrize(
    ("before_confirmation", "expected"),
    (
        pytest.param(
            True,
            "fallback",
            id="comparison-profile",
            marks=pytest.mark.case_detail("比較を開く前の本人情報を取得できない。"),
        ),
        pytest.param(
            False,
            "refresh-required",
            id="result-profile",
            marks=pytest.mark.case_detail("確定後の本人情報を取得できない。"),
        ),
    ),
)
def test_grouped_grant_never_reports_success_if_profile_read_fails(
    grouped_ui: SimpleNamespace, before_confirmation: bool, expected: str
) -> None:
    """比較の開始時と確定直後のプロフィール取得失敗を、成功や空一覧とは扱わない。"""
    unavailable = grouped_ui.client.ResponseError("取得できない", status=503)

    async def flow() -> None:
        if before_confirmation:
            grouped_ui.objects.side_effect = [unavailable]
            status = await grouped_ui.driver.open(grouped_ui.rows)
        else:
            grouped_ui.objects.side_effect = [provider(), provider(), outcome(), unavailable]
            dialog = await open_dialog(grouped_ui)
            result = await grouped_ui.driver.confirm(dialog, "照合")
            assert result.rows is None and result.receipt is None
            status = result.status
        assert status == expected and grouped_ui.driver.review is None

    asyncio.run(flow())
    writes = sum(args[0][0].startswith("/requests/") for args in grouped_ui.objects.await_args_list)
    assert writes == (0 if before_confirmation else 1)


@pytest.mark.parametrize(
    "late",
    (
        pytest.param(
            False,
            id="current",
            marks=pytest.mark.case_detail("操作中の比較画面で提供者の認証が切れる。"),
        ),
        pytest.param(
            True,
            id="earlier-view",
            marks=pytest.mark.case_detail("画面移動の後で前の比較から認証エラーが返る。"),
        ),
    ),
)
def test_grouped_grant_distinguishes_open_session_expiry_by_view(
    grouped_ui: SimpleNamespace, late: bool
) -> None:
    """比較取得の認証エラーは、現在の表示に属するときだけ通常の失効処理に渡す。"""
    expired = grouped_ui.client.ResponseError("再ログインしてください", status=401)

    async def fail(path: str) -> object:
        assert path == "/management-targets"
        if late:
            grouped_ui.driver.invalidate()
        raise expired

    grouped_ui.requests.side_effect = fail

    async def flow() -> None:
        if late:
            assert await grouped_ui.driver.open(grouped_ui.rows) == "stale"
        else:
            with pytest.raises(grouped_ui.client.ResponseError) as caught:
                await grouped_ui.driver.open(grouped_ui.rows)
            assert caught.value.status == 401
        assert grouped_ui.driver.review is None

    asyncio.run(flow())
    grouped_ui.objects.assert_not_awaited()
