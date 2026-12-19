"""役割別の入口、公開審査資料、旧版終了の操作を検証する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import render
from test_required_people_support import Buttons

Module = Callable[[str], ModuleType]


@pytest.mark.parametrize(
    ("owner", "admin", "screens", "links"),
    [
        pytest.param(
            False,
            False,
            ["catalog", "chat"],
            ["catalog", "chat"],
            marks=pytest.mark.case_detail("利用者は探索へ進む"),
        ),
        pytest.param(
            True,
            False,
            ["inventory", "tasks"],
            ["tasks?scope=actionable", "inventory"],
            marks=pytest.mark.case_detail("提供者は担当作業へ進む"),
        ),
        pytest.param(
            False,
            True,
            ["inquiries", "notifications/create"],
            ["inquiries?scope=incoming", "notifications/create"],
            marks=pytest.mark.case_detail("管理者は運営に進む"),
        ),
        pytest.param(
            True,
            True,
            ["notifications", "inventory", "alerts"],
            ["notifications", "inventory", "alerts"],
            marks=pytest.mark.case_detail("兼務者は双方の作業へ進む"),
        ),
    ],
)
def test_home_exposes_only_permitted_work(
    portal_module: Module, owner: bool, admin: bool, screens: list[str], links: list[str]
) -> None:
    """兼務時にも現在の権限を持つ作業だけに移動できる。"""
    home = portal_module("components.home")
    home.ctx.update(me={"owners": ["開発"] if owner else [], "admin": admin, "allowed_screens": screens})
    _, dom = render(portal_module("routing.screen_registry").resolve("home").view)
    assert [node.getAttribute("href") for node in dom.getElementsByTagName("a")] == [
        "#/" + path for path in links
    ]


@pytest.mark.parametrize(
    "allowed",
    [
        pytest.param(None, marks=pytest.mark.case_detail("許可操作を制限しない")),
        pytest.param(["GET /stock"], marks=pytest.mark.case_detail("照会の操作だけを許可する")),
        pytest.param([], marks=pytest.mark.case_detail("すべての操作を非表示にする")),
    ],
)
def test_review_material_obeys_visible_operations(
    portal_module: Module, allowed: list[str] | None
) -> None:
    """公開審査に現在の商品だけの接続確認結果・責任者・許可操作を表示する。"""
    view = portal_module("components.task_detail")
    detail = {
        "id": "stock",
        "revision": 3,
        "published": False,
        "publication_nodes": [
            {"reviewer": "admin", "state": "approved"},
            {"reviewer": "admin", "state": "ready"},
            {"reviewer": "admin", "state": "waiting"},
        ],
        "environments": ["sandbox", "production"],
        "owner": "物流部",
        "publication_guidelines": "倉庫内で利用",
        "spec": {"paths": {"/stock": {"get": {"summary": "照会"}, "post": {"summary": "登録"}}}},
        "allowed_operations": allowed,
    }
    view.ctx["board"] = {"review_asset": detail, "failed_check": ("stock", 3, "接続先が応答しません")}
    _, dom = render(view.publication_material, {"id": "stock", "revision": 3})
    result = dom.toxml()
    assert all(s in result for s in ("物流部", "倉庫内で利用", "接続先が応答しません", "#/api/stock"))
    assert all(f"管理者（{state}）" in result for state in ("承認済み", "承認待ち", "未到達"))
    _, stale = render(view.publication_material, {"id": "stock", "revision": 4})
    assert "成功した結果はまだ記録されていません" in stale.toxml()
    assert "接続先が応答しません" not in stale.toxml()
    assert "公開申請の進捗" not in stale.toxml()
    for operation in ("GET /stock", "POST /stock"):
        assert (operation in result) == (allowed is None or operation in allowed)
    _, other = render(view.publication_material, {"id": "other"})
    assert "参照できるAPI仕様はありません" in other.toxml()
    assert "接続先が応答しません" not in other.toxml()


def test_publication_connection_result_belongs_to_decision(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """判断APIの失敗だけを同じ改訂の接続結果として扱い、取得失敗とは区別する。"""
    view = portal_module("actions.listing_data")
    board: dict[str, tuple[str, int, str]] = {}
    view.ctx.update(board=board, active_board_offsets={})
    error = view.client.ResponseError("接続できない", status=502)
    request = AsyncMock(side_effect=error)
    load = AsyncMock()
    monkeypatch.setattr(view, "value", lambda _: "接続確認")
    monkeypatch.setattr(view.products_api, "decide_publication", request)
    monkeypatch.setattr(view, "load", load)
    asset = {"id": "stock", "revision": 3}
    with pytest.raises(view.client.ResponseError, match="接続できない"):
        asyncio.run(view.review_publication(asset, True, "reason-stock"))
    assert board.pop("failed_check") == ("stock", 3, "接続できない")
    load.assert_not_awaited()

    request.side_effect = None
    load.side_effect = view.client.ResponseError("一覧を取得できない", status=502)
    with pytest.raises(view.client.ResponseError, match="一覧を取得できない"):
        asyncio.run(view.review_publication(asset, True, "reason-stock"))
    assert "failed_check" not in board


@pytest.mark.parametrize(
    ("can_manage", "existing", "expected"),
    [
        pytest.param(
            False,
            [],
            "権限がありません",
            marks=pytest.mark.case_detail("担当外の商品には操作を表示しない"),
        ),
        pytest.param(
            True, ["sandbox"], "環境はありません", marks=pytest.mark.case_detail("全環境を予約済み")
        ),
        pytest.param(
            True, [], "提供終了を予約", marks=pytest.mark.case_detail("未予約の環境だけを選択できる")
        ),
    ],
)
def test_retirement_form_limits_environment(
    portal_module: Module, can_manage: bool, existing: list[str], expected: str
) -> None:
    """担当外の商品と終了予定の重複登録をフォームから選べない。"""
    view = portal_module("components.version_retirement")
    view.ctx.update(
        me={"owners": ["物流部"] if can_manage else []},
        retiring_version={
            "owner": "物流部",
            "name": "配送",
            "environments": ["sandbox"],
            "retirements": existing,
        },
    )
    _, dom = render(view.view)
    assert expected in dom.toxml()
    assert bool(dom.getElementsByTagName("button")) == (can_manage and (not existing))


@pytest.mark.parametrize(
    "outcome",
    [
        pytest.param("missing", marks=pytest.mark.case_detail("移行先が空なら入力を求める")),
        pytest.param("cancel", marks=pytest.mark.case_detail("利用者が予約を取り消す")),
        pytest.param("confirm", marks=pytest.mark.case_detail("利用者が予約を確定する")),
    ],
)
def test_retirement_confirmation_targets_one_version(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    """入力不足と取消では更新せず、確定時は旧版の版番号と指定した環境を送る。"""
    view = portal_module("components.version_retirement")
    view.ctx["retiring_version"] = {"name": "配送", "id": "parcel", "revision": 7}
    ends = "2027-01-01T00:00:00+09:00"
    values = {"retirement-env": "sandbox", "retirement-successor": "v2", "retirement-date": ends}
    if outcome == "missing":
        values["retirement-successor"] = ""
    send, navigate, confirm = (AsyncMock(), AsyncMock(), Mock(return_value=outcome == "confirm"))
    monkeypatch.setattr(view, "value", values.__getitem__)
    monkeypatch.setattr(view.window, "confirm", confirm, raising=False)
    monkeypatch.setattr(view.products, "schedule_retirement", send)
    monkeypatch.setattr(view, "go", navigate)
    if outcome == "missing":
        with pytest.raises(view.client.InputError, match="移行先"):
            asyncio.run(view.schedule())
        confirm.assert_not_called()
    else:
        asyncio.run(view.schedule())
        assert "配送" in confirm.call_args.args[0] and "v2" in confirm.call_args.args[0]
    if outcome == "confirm":
        send.assert_awaited_once_with(
            "parcel", "sandbox", {"successor": "v2", "ends_at": ends, "revision": 7}
        )
        navigate.assert_awaited_once_with("api/parcel")
    else:
        send.assert_not_awaited()
        navigate.assert_not_awaited()


def test_release_sdk_follows_published_contract(portal_module: Module) -> None:
    """公開操作から生成したクライアントは最新版を示し、同名になりうる商品パスを区別する。"""
    import ast

    sdk = portal_module("content.product_sdk")
    paths = {
        "/daily-report": {"get": {}, "delete": {}},
        "/daily_report": {"get": {}},
        "/orders/{order-id}/{order_id}/{order-id}": {
            "get": {
                "parameters": [
                    {"name": "order-id", "in": "path", "schema": {"type": "integer"}},
                    {"name": "order_id", "in": "path", "schema": {"type": "string"}},
                    {"name": "language", "in": "query", "schema": {"type": "string"}},
                ]
            }
        },
    }
    asset = {
        "id": "product",
        "slug": "reports",
        "published": True,
        "releases": [{"number": 2, "api_version": "v2"}, {"number": 1, "api_version": "v1"}],
        "spec": {"paths": paths},
        "allowed_operations": ["GET " + path for path in paths],
    }
    code = sdk.generate(asset)
    tree = ast.parse(code)
    client = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Client")
    methods = [
        node for node in client.body if isinstance(node, ast.FunctionDef) and node.name != "__init__"
    ]
    assert len(methods) == len(set(method.name for method in methods)) == 3
    assert all(method.name.startswith("get_") for method in methods)
    order = next(method for method in methods if "orders" in method.name)
    assert [(arg.arg, ast.unparse(arg.annotation)) for arg in order.args.kwonlyargs if arg.annotation][
        :2
    ] == [("path_order_id", "int"), ("path_order_id_", "str")]
    assert "RELEASE = 2" in code and "API_VERSION = 'v2'" in code and ("PRODUCT = 'reports'" in code)
    unavailable: list[dict[str, object]] = [{"published": False}, {"releases": []}]
    for change in unavailable:
        with pytest.raises(ValueError, match="公開版がありません"):
            sdk.generate({**asset, **change})


def test_application_actions_distinguish_project_environment_and_requester(
    portal_module: Module,
) -> None:
    """複数の申請者・所属・環境がある場合も、利用・審査確認・再申請を正しい対象に結び付ける。"""
    view = portal_module("components.listing_detail")
    me = {"subject": "reader", "projects": ["物流"], "personal_project": "個人"}
    item = {"id": "stock", "published": True, "environments": ["sandbox", "production"]}
    shared = {
        "asset_id": "stock",
        "project": "物流",
        "subject": None,
        "status": "approved",
        "environment": "sandbox",
    }
    rejected = {
        **shared,
        "id": "x",
        "subject": "reader",
        "status": "rejected",
        "decision_reason": "利用目的を追記",
    }
    rights = [
        shared,
        rejected,
        {**shared, "subject": "reader", "environment": "production", "status": "pending"},
        {**rejected, "subject": "other", "id": "unrelated", "decision_reason": "無関係の理由"},
        {**shared, "project": "部署外"},
    ]
    _, dom = render(view.docs_actions, item, me, rights)
    result = dom.toxml()
    assert all(
        text in result
        for text in (
            "共有・検証で試す",
            "個人・本番の審査状況を確認する",
            "利用目的を追記",
            "reapply=x",
            "別の環境・申請対象を選ぶ",
        )
    )
    assert all(text not in result for text in ("unrelated", "無関係の理由", "部署外"))
    _, stopped = render(view.docs_actions, {**item, "suspended": True}, me, rights)
    assert "で試す" not in stopped.toxml()
    _, withdrawn = render(view.docs_actions, {**item, "published": False}, me, [rejected])
    assert "再申請" not in withdrawn.toxml()


def test_clear_shared_limit_only_for_selected_environment(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """検証と本番を併設した商品の本番枠だけを確認し、取消後は再取得せず、確定で一度だけ更新する。"""
    view = portal_module("components.traffic_limits")
    buttons = Buttons(portal_module("components.controls"))
    asset = {"id": "orders", "name": "受注", "environments": ["sandbox", "production"]}
    limits = {"production": {"rate": 10, "burst": 20}}
    read = AsyncMock(side_effect=[limits, {}])
    write = AsyncMock()
    confirm = Mock(side_effect=[False, True])
    monkeypatch.setattr(view, "btn", buttons)
    monkeypatch.setattr(view.window, "confirm", confirm, raising=False)
    monkeypatch.setattr(view.products_api, "traffic_limits", read)
    monkeypatch.setattr(view.products_api, "configure_traffic", write)
    render(view.limits_form, asset)
    buttons.click("共有送信枠を確認")
    _, dom = render(view.limits_form, asset)
    assert dom.toxml().count("送信枠を解除") == 1
    buttons.click("送信枠を解除")
    assert "「受注」の本番環境" in confirm.call_args.args[0]
    assert view.ctx.pop("keep_form") is True
    write.assert_not_awaited()
    read.assert_awaited_once_with("orders")
    assert view.ctx["traffic_editor"] == ("orders", limits)
    buttons.click("送信枠を解除")
    write.assert_awaited_once_with("orders", "production", None)
    assert view.ctx["traffic_editor"] == ("orders", {})
