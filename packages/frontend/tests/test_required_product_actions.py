"""商品登録・検索・掲載・申請で利用者が指定した条件がAPIに正しく渡ることを検証する。"""

import asyncio
import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock
from urllib.parse import parse_qs, urlsplit

import pytest

Module = Callable[[str], Any]


class Nodes(list[Any]):
    """ブラウザーのフォーム・ファイル一覧を表す。"""

    @property
    def length(self) -> int:
        """画面上の項目数を返す。"""
        return len(self)

    def item(self, index: int) -> Any:
        """指定した位置の要素を返す。"""
        return self[index]


@pytest.fixture
def inputs(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """商品用フォームの入力と確認ダイアログをブラウザー境界で置き換える。"""
    import js

    data: dict[str, Any] = {}

    def element(key: str) -> SimpleNamespace:
        value = data.get(key, "")
        return SimpleNamespace(
            value=value,
            checked=value is True,
            children=Nodes(),
            files=Nodes(),
            querySelectorAll=lambda selector: Nodes(),
        )

    monkeypatch.setattr(
        js,
        "document",
        SimpleNamespace(getElementById=element, querySelectorAll=lambda selector: Nodes()),
    )
    monkeypatch.setattr(js.window, "confirm", Mock(return_value=True), raising=False)
    monkeypatch.setattr(js.window, "prompt", lambda message, reason: reason, raising=False)
    monkeypatch.setattr(js.window, "location", SimpleNamespace(hash="#/catalog"), raising=False)

    async def preview(source: str, json_file: bool) -> dict[str, Any]:
        try:
            spec = json.loads(source)
            assert isinstance(spec["info"], dict)
        except (ValueError, KeyError, AssertionError) as exc:
            raise portal_module("apis.client").ResponseError("定義に誤りがあります", status=422) from exc
        return {"spec": spec, "yaml_text": source, "converted": True}

    monkeypatch.setattr(portal_module("apis.products"), "preview_definition", preview)
    return data


def test_search_resets_page_and_submits_filters(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """検索し直すと先頭ページから選択した環境と入力した語句で問い合わせ、返った商品を表示対象にする。"""
    action = portal_module("actions.catalog")
    client = portal_module("apis.client")
    state = portal_module("runtime.portal_ui").ctx
    inputs.update({"search": "東京の倉庫", "filter-env": "production", "filter-tag": "物流"})
    state.update(page=3)
    response = {
        "items": [{"id": "warehouse", "name": "在庫照会"}],
        "total": 1,
        "page_size": 12,
        "page": 1,
    }
    monkeypatch.setattr(action.window, "history", Mock(), raising=False)
    monkeypatch.setattr(action.window, "scrollTo", Mock(), raising=False)
    monkeypatch.setattr(
        client, "request_rows", AsyncMock(return_value=[{"asset_id": "warehouse", "status": "approved"}])
    )
    backend = AsyncMock(return_value=response)
    monkeypatch.setattr(client, "request_object", backend)
    monkeypatch.setattr(action, "load", AsyncMock(side_effect=lambda: None))
    monkeypatch.setattr(action, "route", lambda: "catalog")
    asyncio.run(action.search("catalog"))
    asyncio.run(action.load_catalog("catalog"))
    assert backend.await_args is not None
    parsed = urlsplit(backend.await_args.args[0])
    assert parsed.path == "/catalog-page"
    assert parse_qs(parsed.query) == {
        "inventory": ["false"],
        "page": ["1"],
        "q": ["東京の倉庫"],
        "environment": ["production"],
        "tag": ["物流"],
    }
    assert state["catalog_status"] == {"warehouse": {"approved"}}
    assert state["rows"] == response["items"]
    assert state["page"] == 1 and state["total"] == 1
    asyncio.run(action.turn_page("catalog", 2))
    assert state["page"] == 2


def test_list_actions_do_not_change_another_screen(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """一覧を離れたあと、検索・解除・件数・ページの操作が別の画面を変更しない。"""
    action = portal_module("actions.catalog")
    history = Mock()
    monkeypatch.setattr(action.window, "history", history, raising=False)
    load = AsyncMock()
    monkeypatch.setattr(action, "load", load)
    monkeypatch.setattr(action, "value", Mock(side_effect=AssertionError("別画面から入力を読まない")))
    state = {"query": "以前の条件", "tag": "物流", "env": "production", "page": 2, "size": 24}
    action.ctx.update(state)

    for route in ("api/warehouse", "inventory"):
        monkeypatch.setattr(action, "route", lambda route=route: route)
        asyncio.run(action.search("catalog"))
        asyncio.run(action.clear_search("catalog"))
        asyncio.run(action.change_size("catalog"))
        asyncio.run(action.turn_page("catalog", 4))

    assert {key: action.ctx[key] for key in state} == state
    history.pushState.assert_not_called()
    load.assert_not_awaited()


@pytest.mark.parametrize(
    "personal",
    [
        pytest.param(
            True,
            id="individual",
            marks=pytest.mark.case_detail("本人を対象に利用目的と利用規約への同意を送る"),
        ),
        pytest.param(
            False,
            id="project",
            marks=pytest.mark.case_detail("プロジェクト全員を対象に環境別の利用条件を送る"),
        ),
    ],
)
def test_application_submits_terms_and_answers(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch, personal: bool
) -> None:
    """申請すると、選択した対象・環境・目的に加えて、同意した条件の版と回答を送信する。"""
    action = portal_module("actions.application")
    state = portal_module("runtime.portal_ui").ctx
    state["me"] = {"personal_project": "private-u1"}
    inputs.update(
        {
            "grant-kind": "personal" if personal else "project",
            "project": "finance",
            "environment": "sandbox",
            "reason": "年度末棚卸",
            "agree-sandbox": True,
            "answer-sandbox-0": "Q1",
        }
    )
    offer = {"terms": "同意が必要", "version": "v7", "fields": [{"label": "会計番号", "required": True}]}
    backend = AsyncMock(return_value={"status": "pending"})
    monkeypatch.setattr(portal_module("apis.client"), "api", backend)
    monkeypatch.setattr(action, "go", AsyncMock())
    asyncio.run(action.apply({"id": "stock", "offers": {"sandbox": offer}}))
    backend.assert_awaited_once_with(
        "/apis/stock/requests",
        "POST",
        {
            "project": "finance",
            "personal": personal,
            "environment": "sandbox",
            "reason": "年度末棚卸",
            "answers": {"会計番号": "Q1"},
            "terms_accepted": True,
            "offer_version": "v7",
        },
    )
    assert "申請" in state["message"]


@pytest.mark.parametrize(
    ("initial", "requested"),
    [
        pytest.param(
            False,
            "true",
            id="publish",
            marks=pytest.mark.case_detail("下書きを公開してカタログ掲載を受け付ける"),
        ),
        pytest.param(
            True, "false", id="withdraw", marks=pytest.mark.case_detail("掲載停止は新規受付だけを止める")
        ),
    ],
)
def test_publication_updates_listing_acceptance(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, initial: bool, requested: str
) -> None:
    """掲載を開始または停止したときは掲載状態だけを更新し、最新の商品画面を読み直す。"""
    action = portal_module("actions.listing_data")
    backend, reload = AsyncMock(), AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", backend)
    monkeypatch.setattr(action, "load", reload)
    monkeypatch.setattr(action.window, "confirm", lambda _: True, raising=False)
    asyncio.run(action.publication({"id": "stock", "published": initial}))
    backend.assert_awaited_once_with(f"/apis/stock/publication?published={requested}", "PUT")
    reload.assert_awaited_once_with()


@pytest.mark.parametrize(
    ("initial", "requested"),
    [
        pytest.param(
            False, "true", id="suspend", marks=pytest.mark.case_detail("全環境の呼び出しを一時停止する")
        ),
        pytest.param(
            True,
            "false",
            id="resume",
            marks=pytest.mark.case_detail("一時停止中の商品の呼び出しを再開する"),
        ),
    ],
)
def test_suspension_controls_all_environments(
    portal_module: Module,
    inputs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    initial: bool,
    requested: str,
) -> None:
    """商品単位で一時停止・再開を確認すると、全環境に適用する指定を送る。"""
    action = portal_module("actions.listing_detail")
    backend = AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", backend)
    monkeypatch.setattr(action, "load", AsyncMock())
    inputs["stop-reason"] = "合成の保守"
    asyncio.run(action.change_suspension({"id": "stock", "name": "在庫", "suspended": initial}))
    body = ({"stop_reason": "合成の保守"},) if not initial else ()
    backend.assert_awaited_once_with(f"/apis/stock/suspension?suspended={requested}", "PUT", *body)


def test_delete_listing_sends_seen_revision(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """商品の削除は表示した版を指定し、終了後に提供一覧へ戻る。"""
    action = portal_module("actions.listing_detail")
    backend, go = AsyncMock(), AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", backend)
    monkeypatch.setattr(action, "go", go)
    asyncio.run(action.delete_listing({"id": "stock", "revision": 17, "name": "倉庫照会"}))
    backend.assert_awaited_once_with("/apis/stock?revision=17", "DELETE")
    go.assert_awaited_once_with("inventory")


def test_review_preserves_reason_and_revision(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """提供者の審査は、対象の申請・環境・プロジェクトに理由と判断時点の版を送る。"""
    action = portal_module("actions.requests")
    key = "stock/finance/production"
    inputs[f"reason-{key}"] = "本番の棚卸に必要"
    backend = AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", backend)
    monkeypatch.setattr(action, "load", AsyncMock())
    asyncio.run(action.decide({"id": key, "revision": 12}, "approve"))
    backend.assert_awaited_once_with(
        f"/requests/{key}", "POST", {"action": "approve", "revision": 12, "reason": "本番の棚卸に必要"}
    )


@pytest.mark.parametrize(
    "publish",
    [
        pytest.param(
            False, id="draft", marks=pytest.mark.case_detail("下書きの商品を作成し直ちには公開しない")
        ),
        pytest.param(
            True,
            id="published",
            marks=pytest.mark.case_detail("保存した新規商品の識別子を指定して公開する"),
        ),
    ],
)
def test_register_with_openapi_and_environment(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch, publish: bool
) -> None:
    """新規商品を保存すると選択環境の接続先・仕様・利用条件を登録し、指定時にその商品を公開する。"""
    action = portal_module("actions.listing_editor")
    state = portal_module("runtime.portal_ui").ctx
    state.update(
        detail=None,
        me={
            "owners": ["supply"],
            "targets": {"stock-test": {"environment": "sandbox", "owner": "supply"}},
        },
    )
    spec = {"openapi": "3.0.3", "info": {"title": "在庫照会", "version": "1.0"}, "paths": {}}
    inputs.update(
        {
            "api-slug": "stock",
            "name": "在庫照会",
            "summary": "在庫の集計",
            "catalog-tags": " 棚卸、物流 , ",
            "spec": json.dumps(spec),
            "base-path": "/v1",
            "sandbox": "stock-test",
            "offer-sandbox-instructions": "月末用",
            "offer-sandbox-terms": "倉庫利用",
            "offer-sandbox-route": "provider",
            "release-note": "初回公開",
        }
    )
    client = portal_module("apis.client")
    create, publication = AsyncMock(return_value={"id": "new-stock", "published": False}), AsyncMock()
    monkeypatch.setattr(client, "request_object", create)
    monkeypatch.setattr(client, "api", publication)
    monkeypatch.setattr(portal_module("actions.listing_data"), "load", AsyncMock())
    monkeypatch.setattr(action, "go", AsyncMock())
    asyncio.run(action.register(publish))
    assert create.await_args is not None
    path, method, body = create.await_args.args
    assert (path, method) == ("/apis", "POST")
    assert body["tags"] == ["棚卸", "物流"]
    assert body["spec"] == spec and body["targets"] == {"sandbox": "stock-test"}
    assert (body["slug"], body["name"], body["base_path"], body["release_note"]) == (
        "stock",
        "在庫照会",
        "/v1",
        "初回公開",
    )
    assert body["offers"]["sandbox"]["terms"] == "倉庫利用"
    if publish:
        publication.assert_awaited_once_with("/apis/new-stock/publication?published=true", "PUT")
    else:
        publication.assert_not_awaited()


def test_provider_custom_approval_order_and_questions(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """提供者が設定した承認担当の順序、回答候補、必須か任意かを本番の利用条件として保持する。"""
    import js

    def row(label: str, required: bool, accepted: str) -> Any:
        fields = {
            ".field-name": SimpleNamespace(value=label),
            ".field-required": SimpleNamespace(checked=required),
            ".field-values": SimpleNamespace(value=accepted),
        }
        return SimpleNamespace(querySelector=fields.__getitem__)

    fields = Nodes([row("確認番号", True, "Q1\nQ2"), row("備考", False, "")])
    steps = Nodes([SimpleNamespace(value="department"), SimpleNamespace(value="provider")])
    component = portal_module("components.product_views")
    form = {
        "offer-production-fields": SimpleNamespace(children=fields),
        "offer-production-steps": SimpleNamespace(querySelectorAll=lambda selector: steps),
    }
    monkeypatch.setattr(js.document, "getElementById", form.__getitem__)
    inputs.update(
        {
            "offer-production-instructions": "本番は事前確認",
            "offer-production-terms": "倉庫内のみ",
            "offer-production-route": "custom",
            "offer-production-token-lifetime": "30",
            "offer-production-auto-department": "warehouse",
        }
    )
    offer = component.read_offer("production", inputs.__getitem__)
    assert offer == {
        "instructions": "本番は事前確認",
        "token_lifetime_minutes": 30,
        "auto_department": "warehouse",
        "terms": "倉庫内のみ",
        "route": "custom",
        "steps": ["department", "provider"],
        "fields": [
            {"label": "確認番号", "required": True, "allowed_values": ["Q1", "Q2"]},
            {"label": "備考", "required": False, "allowed_values": []},
        ],
    }


@pytest.mark.parametrize(
    ("answer", "agreed", "reason"),
    [
        pytest.param(
            "",
            True,
            "確認番号",
            id="answer",
            marks=pytest.mark.case_detail("必須の申請項目が空なら項目名を示す"),
        ),
        pytest.param(
            "Q1",
            False,
            "同意",
            id="terms",
            marks=pytest.mark.case_detail("規約への同意がなければ同意を求める"),
        ),
    ],
)
def test_application_requires_answers_and_terms(
    portal_module: Module,
    inputs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    answer: str,
    agreed: bool,
    reason: str,
) -> None:
    """提供者の必須条件が満たされないときは利用申請を送信せず、修正すべき項目を案内する。"""
    action = portal_module("actions.application")
    state = portal_module("runtime.portal_ui").ctx
    state["me"] = {"personal_project": "private-u1"}
    inputs.update(
        {
            "environment": "sandbox",
            "project": "finance",
            "grant-kind": "project",
            "reason": "棚卸",
            "agree-sandbox": agreed,
            "answer-sandbox-0": answer,
        }
    )
    backend = AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", backend)
    offer = {"terms": "同意が必要", "version": "2", "fields": [{"label": "確認番号", "required": True}]}
    with pytest.raises(portal_module("apis.client").InputError, match=reason):
        asyncio.run(action.apply({"id": "s1", "offers": {"sandbox": offer}}))
    backend.assert_not_awaited()


def test_provider_policy_targets_units_and_titles(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """限定公開の部署・プロジェクト、委任先と自動承認条件を表示時の版とともに保存する。"""
    import js

    action = portal_module("actions.listing_detail")
    inputs.update({"policy-visibility": "restricted", "policy-titles": "課長"})
    selections = {
        "projects": ["finance", "warehouse"],
        "departments": ["dept-a"],
        "delegates": ["dept-b"],
        "auto_departments": ["dept-c"],
        "metadata_values": ["warehouse-east"],
    }
    checks = {
        f'input[name="policy-{field}"]:checked': Nodes(SimpleNamespace(value=v) for v in values)
        for field, values in selections.items()
    }
    monkeypatch.setattr(js.document, "querySelectorAll", checks.__getitem__)
    backend = AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", backend)
    monkeypatch.setattr(action, "load", AsyncMock())
    asyncio.run(action.save_policy({"id": "stock", "revision": 14}))
    backend.assert_awaited_once_with(
        "/apis/stock/policy?revision=14",
        "PUT",
        {"visibility": "restricted", "auto_titles": ["課長"], **selections},
    )


def test_manual_browser_send_displays_response(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """URLを直接指定して送ると、接続先専用のヘッダーと本文が使われ、応答状態と本文を画面で読める。"""
    manual = portal_module("components.manual_request")
    inputs.update(
        {
            "manual-key": "",
            "manual-url": "https://inventory.example/items",
            "manual-method": "PATCH",
            "manual-headers": "X-Warehouse: Tokyo",
            "manual-body": '{"stock":17}',
        }
    )
    response = SimpleNamespace(status=200, headers={}, string=AsyncMock(return_value="在庫を更新"))
    send = AsyncMock(return_value=response)
    monkeypatch.setattr(manual, "fetch", send)
    button = SimpleNamespace(
        textContent="送信",
        disabled=True,
        removeAttribute=Mock(),
        setAttribute=Mock(),
        classList=SimpleNamespace(add=Mock(), remove=Mock()),
    )
    result = SimpleNamespace(textContent="")
    asyncio.run(manual.send(button, result))
    assert send.await_args is not None
    (url,) = send.await_args.args
    options = send.await_args.kwargs
    assert url == "https://inventory.example/items"
    assert options["headers"] == {"x-warehouse": "Tokyo"} and options["body"] == '{"stock":17}'
    assert options["credentials"] == "omit" and options["method"] == "PATCH"
    assert "200" in result.textContent and "在庫を更新" in result.textContent
    assert not button.disabled


def test_trial_issues_personal_product_key(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """API Docsの初回発行は選択プロジェクトと商品のみに使う短期の個人認証情報を作る。"""
    docs = portal_module("components.api_docs")
    result = {"id": "key-1", "name": "在庫照会用"}
    issue = AsyncMock(return_value=result)
    monkeypatch.setattr(portal_module("apis.client"), "request_object", issue)
    key = asyncio.run(docs.trial_key_issuer({"id": "stock", "name": "在庫照会"})("finance"))
    assert key == result and issue.await_args is not None
    path, method, payload = issue.await_args.args
    assert (path, method) == ("/credentials", "POST")
    assert (payload["project"], payload["kind"], payload["mode"], payload["api_ids"]) == (
        "finance",
        "personal",
        "bearer",
        ["stock"],
    )
    assert "在庫照会" in payload["name"]


@pytest.mark.parametrize(
    "owner",
    [
        pytest.param(
            False,
            id="consumer",
            marks=pytest.mark.case_detail("利用者は商品仕様、認証情報と利用申請を取得する"),
        ),
        pytest.param(
            True,
            id="provider",
            marks=pytest.mark.case_detail(
                "提供者は公開範囲と操作権限をそれぞれの設定画面でのみ取得する"
            ),
        ),
    ],
)
def test_listing_loads_appropriate_details(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, owner: bool
) -> None:
    """利用者と提供者が詳細を切り替えたとき、表示するページの情報だけを読み込む。"""
    action = portal_module("actions.listing_data")
    state = portal_module("runtime.portal_ui").ctx
    state.update(me={"owners": ["supply"] if owner else [], "admin": False})
    forms = {
        "/apis/stock": {
            "id": "stock",
            "owner": "supply",
            "published": True,
            "environments": ["sandbox"],
            "offers": {"sandbox": {}},
            "releases": [{"number": 1}],
        },
        "/apis/stock/policy": {"visibility": "restricted"},
        "/apis/stock/operation-policy": {"permissions": {}},
        "/workspace": {"units": []},
    }
    collections = {"/keys": [{"id": "k1"}], "/requests?asset_id=stock": [{"id": "r1"}]}
    client = portal_module("apis.client")
    records, rows = (
        AsyncMock(side_effect=forms.__getitem__),
        AsyncMock(side_effect=collections.__getitem__),
    )
    monkeypatch.setattr(client, "request_object", records)
    monkeypatch.setattr(client, "request_rows", rows)
    asyncio.run(action.load_listing("api/stock"))
    assert state["detail"] == forms["/apis/stock"]
    assert state["rights"] == collections["/requests?asset_id=stock"]
    assert state["keys"] == collections["/keys"]
    assert [call.args[0] for call in records.await_args_list] == ["/apis/stock"], (
        "[product-page-reads] 管理設定は各設定ページで読み込む"
    )
    for section, extra, expected_rows in [
        (
            "visibility",
            {"/apis/stock/policy", "/workspace"} if owner else set(),
            set() if owner else set(collections),
        ),
        (
            "permissions",
            {"/apis/stock/operation-policy"} if owner else set(),
            set() if owner else set(collections),
        ),
        ("conditions", set(), {"/requests?asset_id=stock"}),
        ("releases", set(), set()),
        ("control", set(), set(collections)),
    ]:
        records.reset_mock()
        rows.reset_mock()
        monkeypatch.setattr(action, "route_params", lambda current=section: {"view": current})
        asyncio.run(action.load_listing("api/stock"))
        queried = {call.args[0] for call in records.await_args_list}
        assert queried == {"/apis/stock"} | extra, section
        assert {call.args[0] for call in rows.await_args_list} == expected_rows, section


def test_upload_updates_existing_listing_with_openapi_metadata(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """既存商品の仕様をJSONファイルで変更すると、入力済みの名称を維持して説明を取り込み、識別名と表示中の版を保って更新する。"""
    import js

    action = portal_module("actions.listing_editor")
    state = portal_module("runtime.portal_ui").ctx
    state.update(
        detail={
            "id": "stock-id",
            "slug": "stock",
            "name": "在庫一覧",
            "published": True,
            "revision": 12,
        },
        me={"owners": ["supply"], "targets": {"live": {"owner": "supply", "environment": "production"}}},
    )
    js.window.location.hash = "#/edit/stock-id"
    inputs.update(
        {
            "name": "在庫一覧",
            "production": "live",
            "offer-production-route": "provider",
            "release-note": "公開版を更新",
        }
    )
    example = {
        "openapi": "3.1.0",
        "info": {"title": "倉庫の在庫", "version": "2.1", "description": "棚番ごとの在庫です"},
        "paths": {"/items": {"get": {"responses": {"200": {"description": "在庫一覧"}}}}},
    }
    upload = SimpleNamespace(
        name="inventory.json", size=340, text=AsyncMock(return_value=json.dumps(example))
    )
    original = js.document.getElementById
    monkeypatch.setattr(
        js.document,
        "getElementById",
        lambda key: SimpleNamespace(files=Nodes([upload])) if key == "spec-file" else original(key),
    )
    api = AsyncMock(return_value={"id": "stock-id", "published": False})
    monkeypatch.setattr(portal_module("apis.client"), "request_object", api)
    monkeypatch.setattr(action, "go", AsyncMock())
    asyncio.run(action.register())
    assert api.await_args is not None
    path, method, payload = api.await_args.args
    assert (path, method) == ("/apis/stock-id?revision=12", "PUT")
    assert payload["name"] == "在庫一覧" and payload["summary"] == "棚番ごとの在庫です"
    assert payload["slug"] == "stock" and payload["spec"] == example
    assert payload["targets"] == {"production": "live"}


def test_create_requires_product_identifier(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """新規商品にAPI識別名を入力しないと必要な項目を知らせ、商品を作成しない。"""
    state = portal_module("runtime.portal_ui").ctx
    state.update(detail=None, me={"owners": ["supply"], "targets": {}})
    create = AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "request_object", create)
    for publish in (False, True):
        inputs.update({"name": "   ", "spec": '{"info":{"title":"在庫"}}'})
        with pytest.raises(portal_module("apis.client").FieldError, match="API名"):
            asyncio.run(portal_module("actions.listing_editor").register(publish))
    inputs["name"] = "在庫"
    with pytest.raises(portal_module("apis.client").InputError, match="識別名"):
        asyncio.run(portal_module("actions.listing_editor").register())
    create.assert_not_awaited()


def test_cancel_confirmation_leaves_publication_and_grants(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """停止・削除の確認を取り消したときは状態変更を送らず、商品と利用権を維持する。"""
    import js

    action = portal_module("actions.listing_detail")
    confirmation = Mock(return_value=False)
    monkeypatch.setattr(js.window, "confirm", confirmation)
    api, go = AsyncMock(), AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", api)
    monkeypatch.setattr(action, "go", go)
    product = {
        "id": "stock-old",
        "name": "在庫",
        "suspended": False,
        "revision": 7,
        "spec": {"info": {"version": "1.0"}},
    }
    inputs["stop-reason"] = "合成の保守"
    asyncio.run(action.change_suspension(product))
    assert confirmation.call_count == 1
    asyncio.run(action.delete_listing(product))
    message = confirmation.call_args.args[0]
    assert "削除するAPI：在庫（ID：stock-old）" in message
    assert "API仕様の版：1.0" in message
    assert "既存の利用権と審査中の利用申請を終了" in message
    assert "監査記録は保持" in message, "[delete-confirm-audit-retained]"
    asyncio.run(action.delete_listing({**product, "spec": None}))
    assert "API仕様の版" not in confirmation.call_args.args[0]
    api.assert_not_awaited()
    go.assert_not_awaited()


def test_download_preserves_original_openapi_yaml(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """OpenAPI原本をダウンロードすると商品名の付いたYAMLファイルに登録済みの仕様全体を保存する。"""
    import js

    detail = portal_module("components.listing_detail")
    chunks: list[str] = []
    array = SimpleNamespace(push=chunks.append)
    blob = object()
    monkeypatch.setattr(js.window, "Object", SimpleNamespace(new=SimpleNamespace), raising=False)
    monkeypatch.setattr(js.window, "Array", SimpleNamespace(new=lambda: array), raising=False)
    monkeypatch.setattr(
        js.window,
        "Blob",
        SimpleNamespace(new=lambda content, opts: blob if opts.type == "application/yaml" else None),
        raising=False,
    )
    save = Mock()
    monkeypatch.setattr(detail, "save_blob", save)
    yaml_text = "openapi: 3.1.0\ninfo: {title: 棚卸, version: '1.0'}\n"
    detail.download_spec({"id": "stock", "name": "棚卸", "yaml_text": yaml_text})
    save.assert_called_once_with(blob, "棚卸.openapi.yaml")
    assert "".join(chunks) == yaml_text


def test_manual_click_prevents_duplicate_during_send(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """URL直接指定の送信ボタンを連続して押しても通信は一度だけで、完了後は再び操作できる。"""
    manual = portal_module("components.manual_request")
    inputs.update(
        {
            "manual-key": "",
            "manual-url": "https://warehouse.example/health",
            "manual-method": "GET",
            "manual-headers": "",
            "manual-body": "",
        }
    )
    result = SimpleNamespace(textContent="")
    fields = {key: SimpleNamespace(value=value) for key, value in inputs.items()}
    fields["manual-response"] = result
    fields["manual-save-inputs"] = SimpleNamespace(checked=False)
    monkeypatch.setattr(manual, "document", SimpleNamespace(getElementById=fields.__getitem__))
    button = SimpleNamespace(
        textContent="送信する",
        disabled=False,
        setAttribute=Mock(),
        removeAttribute=Mock(),
        classList=SimpleNamespace(add=Mock(), remove=Mock()),
    )
    event = SimpleNamespace(target=button, currentTarget=button, preventDefault=Mock())
    send = AsyncMock(return_value=SimpleNamespace(status=200, string=AsyncMock(return_value="正常")))
    monkeypatch.setattr(manual, "fetch", send)

    async def click_twice() -> None:
        pending = asyncio.all_tasks()
        manual.submit(event)
        assert button.disabled
        manual.submit(event)
        await asyncio.gather(*(asyncio.all_tasks() - pending))

    asyncio.run(click_twice())
    send.assert_awaited_once()
    assert not button.disabled and "200" in result.textContent and "正常" in result.textContent


@pytest.mark.parametrize(
    "audience",
    [
        pytest.param(
            [],
            id="unassigned",
            marks=pytest.mark.case_detail("公開先がなくても限定公開の商品を全体公開に変更しない"),
        ),
        pytest.param(
            ["employee"],
            id="employee",
            marks=pytest.mark.case_detail("社員という任意属性だけを公開先に指定できる"),
        ),
    ],
)
def test_metadata_only_audience_is_saved_as_restricted(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch, audience: list[str]
) -> None:
    """部署・プロジェクトの公開先を指定しない商品で、選択した任意属性の値と限定公開の指定を一緒に保存する。"""
    import js

    page = portal_module("actions.listing_detail")
    inputs.update({"policy-visibility": "restricted", "policy-titles": ""})

    def checked(selector: str) -> Nodes:
        if selector == 'input[name="policy-metadata_values"]:checked':
            return Nodes(SimpleNamespace(value=value) for value in audience)
        return Nodes()

    monkeypatch.setattr(js.document, "querySelectorAll", checked)
    save = AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", save)
    monkeypatch.setattr(page, "load", AsyncMock())
    asyncio.run(page.save_policy({"id": "stock", "revision": 8}))
    save.assert_awaited_once_with(
        "/apis/stock/policy?revision=8",
        "PUT",
        {
            "visibility": "restricted",
            "projects": [],
            "departments": [],
            "metadata_values": audience,
            "auto_titles": [],
            "auto_departments": [],
            "delegates": [],
        },
    )


def test_publication_settings_and_decisions_use_displayed_revision(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """受信画面で設定した個人指名と段階順を保存し、判断時の商品版と理由を送信する。"""
    action = portal_module("actions.requests")
    detail = portal_module("actions.listing_data")
    client = portal_module("apis.client")
    state = portal_module("runtime.portal_ui").ctx
    state.update(me={"admin": False})
    requests = AsyncMock(return_value=[])
    monkeypatch.setattr(client, "request_rows", requests)
    fetch = AsyncMock(return_value={"revision": 3, "steps": ["admin"]})
    monkeypatch.setattr(client, "request_object", fetch)
    asyncio.run(action.load_requests("mine"))
    asyncio.run(action.load_requests("inbox"))
    fetch.assert_not_awaited()
    state["me"]["admin"] = True
    asyncio.run(action.load_requests("inbox"))
    assert fetch.await_args_list[-1].args == ("/publication-policy",)
    assert state["publication_policy"]["revision"] == 3
    name = SimpleNamespace(value="")
    manual = SimpleNamespace(
        value="person/", closest=lambda _: SimpleNamespace(querySelector=lambda _: name)
    )
    steps = Nodes([manual, SimpleNamespace(value="admin")])
    monkeypatch.setattr(
        action,
        "document",
        SimpleNamespace(getElementById=lambda _: SimpleNamespace(querySelectorAll=lambda _: steps)),
    )
    monkeypatch.setattr(action, "value", lambda _: "接続仕様を確認")
    send = AsyncMock()
    monkeypatch.setattr(client, "api", send)
    monkeypatch.setattr(action, "load", AsyncMock())
    with pytest.raises(client.InputError, match="ユーザー名"):
        asyncio.run(action.save_guidelines())
    send.assert_not_awaited()
    name.value = " person@example.test "
    asyncio.run(action.save_guidelines())
    send.assert_awaited_once_with(
        "/publication-policy",
        "PUT",
        {
            "revision": 3,
            "guidelines": "接続仕様を確認",
            "steps": ["person/person@example.test", "admin"],
        },
    )
    inputs["publication-reason"] = "方針に適合"
    monkeypatch.setattr(detail, "go", AsyncMock())
    asyncio.run(detail.review_publication({"id": "s1", "revision": 7}, False))
    send.assert_awaited_with(
        "/apis/s1/publication-decisions",
        "POST",
        {"revision": 7, "approved": False, "reason": "方針に適合"},
    )


def test_review_requires_reason_and_confirmation(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """取消理由が空なら入力欄を示し、理由を入れても確認を取り消すと利用権を維持する。"""
    action = portal_module("actions.requests")
    client = portal_module("apis.client")
    row = {"id": "r1", "revision": 3, "asset_name": "棚卸"}
    review = AsyncMock()
    confirm = Mock(return_value=None)
    monkeypatch.setattr(action.access_api, "review", review)
    monkeypatch.setattr(portal_module("js").window, "prompt", confirm)
    with pytest.raises(client.FieldError) as error:
        asyncio.run(action.decide(row, "revoke"))
    assert "reason-r1" in error.value.fields
    confirm.assert_not_called()
    inputs["reason-r1"] = "利用終了"
    asyncio.run(action.decide(row, "revoke"))
    confirm.assert_called_once()
    assert "棚卸" in confirm.call_args.args[0]
    review.assert_not_awaited()


def test_save_confirms_only_affected_environments(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """全環境の仕様変更と環境別の規約変更で終了件数を区別し、キャンセル時は送信しない。"""
    action = portal_module("actions.listing_editor")
    action.window.location.hash = "#/edit/stock"
    targets = {
        "test": {"environment": "sandbox", "owner": "supply"},
        "live": {"environment": "production", "owner": "supply"},
    }
    spec = {"info": {"title": "在庫"}, "paths": {}}
    inputs.update(
        {
            "name": "在庫",
            "spec": json.dumps(spec),
            "base-path": "/v1",
            "sandbox": "test",
            "production": "live",
            "responsible": "owner",
        }
    )
    for env in ("sandbox", "production"):
        inputs[f"offer-{env}-route"] = "legacy"
    row = {
        "id": "stock",
        "revision": 2,
        "slug": "inventory",
        "spec": spec,
        "base_path": "/v1",
        "bindings": {"sandbox": "test", "production": "live"},
        "offers": {"sandbox": {}, "production": {}},
    }
    action.ctx.update(detail=row, me={"targets": targets})

    def preview(_key: str, _revision: int, data: dict[str, Any]) -> dict[str, Any]:
        changed = data["base_path"] != "/v1"
        terms = bool(data["offers"]["production"]["terms"])
        return {
            "environments": {
                "sandbox": {"approved": 3 if changed else 0, "pending": 1 if changed else 0},
                "production": {"approved": 2 if terms else 0, "pending": 6 if terms else 0},
            },
            "added": [],
            "changed": [],
            "removed": [],
            "warnings": [],
            "definition_changed": False,
        }

    current = AsyncMock(side_effect=preview)
    save = AsyncMock(return_value={"id": "stock", "published": True})
    monkeypatch.setattr(action.products_api, "change_preview", current)
    monkeypatch.setattr(action.products_api, "update_asset", save)
    monkeypatch.setattr(action, "go", AsyncMock())
    asyncio.run(action.register())
    current.assert_awaited_once()
    save.assert_awaited_once()
    save.reset_mock()
    inputs["offer-production-terms"] = "新規約"
    action.window.confirm.return_value = False
    asyncio.run(action.register())
    assert "本番　終了する利用権 2件・審査中の申請 6件" in action.window.confirm.call_args.args[0]
    save.assert_not_awaited()
    inputs["base-path"] = "/v2"
    row["publication_stage"] = "admin"
    action.window.confirm.return_value = True
    asyncio.run(action.register())
    message = action.window.confirm.call_args.args[0]
    assert "終了する利用権 3件・審査中の申請 1件" in message and "公開申請も終了" in message
    assert save.await_args is not None and save.await_args.args[2]["base_path"] == "/v2"


def test_registration_errors_identify_correct_control(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """識別名、接続先、貼り付けた仕様とアップロードした仕様のエラーを区別する。"""
    action = portal_module("actions.listing_editor")
    action.ctx["me"] = {"targets": {"test": {"environment": "sandbox", "owner": "supply"}}}
    inputs.update(name="在庫", spec='{"info":{"title":"在庫"}}')
    for patch, field in (
        ({"name": "在庫", "api-slug": "invalid name"}, "api-slug"),
        ({"api-slug": "valid"}, "sandbox"),
        ({"sandbox": "test", "spec": '{"info":false}'}, "spec"),
    ):
        inputs.update(patch)
        with pytest.raises(action.client.FieldError) as error:
            asyncio.run(action.register())
        assert field in error.value.fields
    document = portal_module("actions.definition_preview").document
    original = document.getElementById
    file = SimpleNamespace(name="invalid.json", size=500001, text=AsyncMock(return_value="invalid"))
    monkeypatch.setattr(
        document,
        "getElementById",
        lambda key: SimpleNamespace(files=Nodes([file])) if key == "spec-file" else original(key),
    )
    for size in (500001, 8):
        file.size = size
        with pytest.raises(action.client.FieldError) as error:
            asyncio.run(action.register())
        assert set(error.value.fields) == {"spec-file"}


def test_public_url_without_assigned_target(
    portal_module: Module, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """割り当て済み接続先がなくても、提供プロジェクトを指定して本番URLを登録できる。"""
    action = portal_module("actions.listing_editor")
    action.ctx.update(me={"owners": ["supply", "sales"], "targets": {}})
    inputs.update(
        {
            "api-slug": "orders",
            "name": "注文",
            "spec": '{"info":{"title":"注文"}}',
            "production": ":public-url",
        }
    )
    for control, patch in (("listing-owner", {}), ("url-production", {"listing-owner": "sales"})):
        inputs.update(patch)
        with pytest.raises(action.client.FieldError) as error:
            asyncio.run(action.register())
        assert control in error.value.fields
    inputs["url-production"] = "https://api.example.org/v1"
    save = AsyncMock(return_value={"id": "orders", "published": False})
    monkeypatch.setattr(action.products_api, "create_asset", save)
    monkeypatch.setattr(action, "go", AsyncMock())
    asyncio.run(action.register())
    assert save.await_args is not None
    data = save.await_args.args[0]
    assert data["owner"] == "sales" and data["targets"] == {"production": inputs["url-production"]}
    assert set(data["offers"]) == {"production"}


def test_reapply_source_visibility(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> None:
    """同じ商品の申請でも他人の却下理由や所属を失ったプロジェクトを復元しない。"""
    screen = portal_module("pages.discover.application")
    screen.ctx["me"] = {"subject": "me", "projects": ["p"], "personal_project": "self/me"}
    row = {
        "id": "r",
        "asset_id": "a",
        "status": "rejected",
        "applicant": "me",
        "project": "p",
        "environment": "production",
    }
    monkeypatch.setattr(screen, "route_params", lambda: {"reapply": "r"})
    monkeypatch.setattr(
        screen.products_api, "asset", AsyncMock(return_value={"environments": ["production"]})
    )
    for changes in (
        {"applicant": "other"},
        {"status": "pending"},
        {"project": "lost"},
        {"environment": "sandbox"},
        {},
    ):
        source = {**row, **changes}
        monkeypatch.setattr(screen.access_api, "asset_requests", AsyncMock(return_value=[source]))
        asyncio.run(screen.load_application("apply/a"))
        assert screen.ctx["reapply_source"] == ({} if changes else row)


def test_withdraw_dialog_validates_current_owner_row_before_writing(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """本人の最新申請だけが確定でき、古い行・空欄・別画面・別人では送信しない。"""
    action = portal_module("actions.requests")
    client = portal_module("apis.client")
    row = {"id": "r1", "revision": 12, "status": "pending", "applicant": "owner"}
    review = AsyncMock()
    load = AsyncMock()
    reason = Mock(return_value="不要になった")
    monkeypatch.setattr(action, "viewer", lambda: "owner")
    monkeypatch.setattr(action, "route", lambda: "mine")
    monkeypatch.setattr(action, "value", reason)
    monkeypatch.setattr(action.access_api, "review", review)
    monkeypatch.setattr(action, "load", load)
    action.ctx["rows"] = [row]
    for viewer, route, selected in (
        ("other", "mine", row),
        ("", "mine", row),
        ("owner", "inbox", row),
        ("owner", "mine", dict(row)),
    ):
        monkeypatch.setattr(action, "viewer", lambda: viewer)
        monkeypatch.setattr(action, "route", lambda: route)
        with pytest.raises(client.FieldError):
            asyncio.run(action.withdraw_from_dialog(selected, "reason"))
    row["status"] = "approved"
    with pytest.raises(client.FieldError):
        asyncio.run(action.withdraw_from_dialog(row, "reason"))
    row["status"] = "pending"
    reason.return_value = ""
    with pytest.raises(client.FieldError):
        asyncio.run(action.withdraw_from_dialog(row, "reason"))
    review.assert_not_awaited()
    load.assert_not_awaited()
    reason.return_value = "不要になった"
    asyncio.run(action.withdraw_from_dialog(row, "reason"))
    review.assert_awaited_once_with(
        "r1", {"action": "withdraw", "revision": 12, "reason": "不要になった"}
    )
    load.assert_awaited_once()


@pytest.mark.parametrize(
    "status",
    [
        pytest.param(409, marks=pytest.mark.case_detail("競合後に最新申請を読む")),
        pytest.param(503, marks=pytest.mark.case_detail("障害時に成功扱いしない")),
    ],
)
def test_withdraw_dialog_handles_conflict_without_retry_or_false_success(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    """競合は最新状態へ戻し、他の障害は成功表示や再送をしない。"""
    action = portal_module("actions.requests")
    client = portal_module("apis.client")
    row = {"id": "r1", "revision": 12, "status": "pending", "subject": "owner"}
    review = AsyncMock(side_effect=client.ResponseError("失敗", status=status))
    load = AsyncMock()
    monkeypatch.setattr(action, "viewer", lambda: "owner")
    monkeypatch.setattr(action, "route", lambda: "mine")
    monkeypatch.setattr(action, "value", lambda _: "不要になった")
    monkeypatch.setattr(action.access_api, "review", review)
    monkeypatch.setattr(action, "load", load)
    action.ctx.update(rows=[row], message="")
    if status == 409:
        asyncio.run(action.withdraw_from_dialog(row, "reason"))
        load.assert_awaited_once()
        assert action.ctx["error"] is True
        assert "別の操作" in action.ctx["message"]
    else:
        with pytest.raises(client.ResponseError):
            asyncio.run(action.withdraw_from_dialog(row, "reason"))
        load.assert_not_awaited()
        assert action.ctx["message"] == ""
    review.assert_awaited_once_with(
        "r1", {"action": "withdraw", "revision": 12, "reason": "不要になった"}
    )
