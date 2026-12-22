"""提供者の共有利用権をまとめても、取消結果を他の対象へ持ち越さないことを確かめる。"""

from collections.abc import Callable
from types import ModuleType

import pytest


def managed_row(
    asset: str, project: str, environment: str = "production", **changes: object
) -> dict[str, object]:
    """既存管理一覧が返す、合成した一行を作る。"""
    return {
        "id": f"{asset}/{project}/{environment}",
        "project": project,
        "project_name": project.title(),
        "asset_name": "同名商品",
        "environment": environment,
        "subject": None,
        "revision": 8,
        **changes,
    }


def target(asset: str, project: str, environment: str = "production") -> dict[str, str]:
    """既存の管理対象一覧と同じ識別子の関係を持つ、合成した一行を作る。"""
    return {
        "id": f"{asset}/{project}/{environment}",
        "asset_id": asset,
        "project": project,
        "environment": environment,
    }


def provider(**changes: object) -> dict[str, object]:
    """提供者だけの既存画面範囲を表す。"""
    return {
        "subject": "sample-provider",
        "owners": ["synthetic-owner"],
        "leads": [],
        "admin": False,
        "auditor": False,
        "allowed_screens": ["managed-grants", "inventory"],
        **changes,
    }


def outcome(**changes: object) -> dict[str, object]:
    """通常の確定済み取消に対する同じ共有利用権の応答を表す。"""
    return {
        "id": "widget/east/production",
        "asset_id": "widget",
        "project": "east",
        "environment": "production",
        "subject": None,
        "revision": 9,
        "status": "revoked",
        **changes,
    }


def test_provider_group_uses_exact_product_and_environment(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """同名商品や別環境、個人を混ぜず、同じ商品・環境の共有だけをまとめる。"""
    groups = portal_module("components.managed_grant_group")
    east = target("widget", "east")
    sources = [
        east,
        dict(east),
        target("widget", "west"),
        target("different", "west"),
        target("widget", "east", "sandbox"),
    ]
    rows = [
        managed_row("widget", "east"),
        managed_row("widget", "west"),
        managed_row("different", "west"),
        managed_row("widget", "east", "sandbox"),
        managed_row("widget", "east", id="widget/east/production/member", subject="member"),
    ]
    assert groups.provider_scope(provider()).owners == {"synthetic-owner"}
    changes: tuple[dict[str, object], ...] = (
        {"admin": True},
        {"auditor": True},
        {"leads": ["team"]},
        {"owners": []},
        {"allowed_screens": ["inventory"]},
        {"subject": ""},
    )
    for change in changes:
        assert groups.provider_scope(provider(**change)) is None
    result = groups.paired_grants(rows, sources)
    assert result is not None
    assert [r.id for r in result] == [r["id"] for r in rows[:4]]
    assert [r.project for r in groups.group_members(result, result[0].group)] == ["east", "west"]


def test_provider_group_rejects_incomplete_or_ambiguous_inputs(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """旧一覧への切替が必要な欠落、矛盾、部分応答を見分ける。"""
    groups = portal_module("components.managed_grant_group")
    row, source = managed_row("widget", "east"), target("widget", "east")
    numbered = portal_module("apis.client").NumberedRows
    for rows, targets in (
        ([row], []),
        ([row], [source, {**source, "asset_id": "mismatched"}]),
        ([row], [{**source, "project": "wrong"}]),
        ([row], [{**source, "environment": "sandbox"}]),
        ([row], [{**source, "asset_id": None}]),
        ([row], None),
        ([row, row], [source]),
        ([{**row, "revision": True}], [source]),
        ([{key: val for key, val in row.items() if key != "subject"}], [source]),
        (numbered([row], 4), [source]),
        ([row], numbered([source], 4)),
    ):
        assert groups.paired_grants(rows, targets) is None


@pytest.mark.parametrize(
    "changed",
    (
        pytest.param(
            {"id": "widget/west/production"},
            id="wrong-id",
            marks=pytest.mark.case_detail("別の共有利用権のIDを表示に採用しない。"),
        ),
        pytest.param(
            {"asset_id": "other"},
            id="wrong-asset",
            marks=pytest.mark.case_detail("別の商品を採用しない。"),
        ),
        pytest.param(
            {"project": "west"},
            id="wrong-project",
            marks=pytest.mark.case_detail("別のプロジェクトを採用しない。"),
        ),
        pytest.param(
            {"environment": "sandbox"},
            id="wrong-environment",
            marks=pytest.mark.case_detail("別の提供環境を採用しない。"),
        ),
        pytest.param(
            {"subject": "member"},
            id="wrong-subject",
            marks=pytest.mark.case_detail("共有用と個人用を取り違えない。"),
        ),
        pytest.param(
            {"status": "approved"},
            id="wrong-status",
            marks=pytest.mark.case_detail("承認済みを取消済みと表示しない。"),
        ),
        pytest.param(
            {"revision": 8}, id="old-revision", marks=pytest.mark.case_detail("更新前の版を採用しない。")
        ),
        pytest.param(
            {"revision": 9.0},
            id="non-integer-revision",
            marks=pytest.mark.case_detail("数値形式の不一致を採用しない。"),
        ),
    ),
)
def test_provider_receipt_requires_same_returned_right(
    portal_module: Callable[[str], ModuleType], changed: dict[str, object]
) -> None:
    """返信のどの対象項目も他の利用権に置き換えない。"""
    groups = portal_module("components.managed_grant_group")
    (grant,) = groups.paired_grants([managed_row("widget", "east")], [target("widget", "east")])
    assert groups.confirmed_response(outcome(), grant)
    assert not groups.confirmed_response(outcome(**changed), grant)
    assert not groups.confirmed_response({k: v for k, v in outcome().items() if k != "subject"}, grant)


def _group_fixture(groups: ModuleType) -> tuple[object, ...]:
    east = managed_row("widget", "east")
    west = managed_row("widget", "west")
    sources = [target("widget", "east"), target("widget", "west")]
    scope = groups.provider_scope(provider())
    paired = groups.paired_grants([east, west], sources)
    fresh = groups.paired_grants([west], sources)
    return scope, paired, fresh


def test_provider_review_confirms_once_and_keeps_only_authoritative_receipt(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """取消は送らず、正規の確定結果と最新一覧が揃う場合だけ同じ対象を一時表示する。"""
    groups = portal_module("components.managed_grant_group")
    scope, paired, fresh = _group_fixture(groups)
    view = groups.GrantReview(scope, paired)
    assert view.select_grant(view.grants[0])
    first = view.open()
    assert first is not None
    assert not view.begin(first, scope, "  ")
    assert not view.begin(first, scope, "あ" * 1001)
    assert view.cancel(first)
    assert not view.begin(first, scope, "取消理由")
    dialog = view.open()
    assert dialog is not None
    assert view.begin(dialog, scope, "取消理由")
    assert not view.begin(dialog, scope, "取消理由")
    assert not view.cancel(dialog)
    assert not view.clear_selection()
    assert not view.select_grant(view.grants[1])
    assert view.waiting(dialog, scope)
    receipt = view.finish(dialog, scope, outcome(), fresh)
    assert receipt is not None
    assert receipt.revoked.project == "east"
    assert [grant.project for grant in receipt.remaining] == ["west"]
    assert view.selected is None
    assert not view.waiting(dialog, scope)
    assert view.clear_selection()
    assert view.receipt is None and view.grants == fresh
    view.invalidate()
    assert view.grants == ()


@pytest.mark.parametrize(
    "mode",
    (
        pytest.param(
            "missing",
            id="missing",
            marks=pytest.mark.case_detail("再取得できなければ、取消後の一覧を表示しない。"),
        ),
        pytest.param(
            "still-active",
            id="still-active",
            marks=pytest.mark.case_detail("同じ利用権がまだ一覧にあれば取消済みと表示しない。"),
        ),
        pytest.param(
            "different-provider",
            id="different-provider",
            marks=pytest.mark.case_detail("別の提供者には前回の結果を引き継がない。"),
        ),
        pytest.param(
            "left-and-returned",
            id="left-and-returned",
            marks=pytest.mark.case_detail("同じURLに戻っても開き直す前の結果を取り込まない。"),
        ),
    ),
)
def test_provider_review_does_not_prepare_a_stale_receipt(
    portal_module: Callable[[str], ModuleType], mode: str
) -> None:
    """権限・画面変更、取得失敗、同じ利用権が復活した場合に古い結果を表示しない。"""
    groups = portal_module("components.managed_grant_group")
    scope, paired, fresh = _group_fixture(groups)
    view = groups.GrantReview(scope, paired)
    assert view.select_grant(view.grants[0])
    dialog = view.open()
    assert dialog is not None and view.begin(dialog, scope, "取消理由")
    if mode == "left-and-returned":
        view.invalidate()
        new_view = groups.GrantReview(scope, paired)
        assert new_view.select_grant(new_view.grants[0])
        assert new_view.finish(dialog, scope, outcome(), fresh) is None
    elif mode == "different-provider":
        scope = groups.provider_scope(provider(subject="another-provider"))
    elif mode == "still-active":
        fresh = paired
    else:
        fresh = None
    assert view.finish(dialog, scope, outcome(), fresh) is None and view.receipt is None
    if mode == "different-provider":
        assert view.grants == () and view.selected is None
