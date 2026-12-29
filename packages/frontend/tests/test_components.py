"""表示部品と操作ガイドを検証する。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import parse_qsl, urlsplit
from xml.dom.minidom import Document

import pytest
from puepy import Page
from puepy.core import Tag


def render(component: Callable[..., object], *args: Any) -> tuple[Page, Any]:
    class ComponentPage(Page):
        def populate(self) -> None:
            component(*args)

    page = ComponentPage()
    with page:
        page.generate_children()
    with patch.object(Tag, "document", Document()):
        return page, page.render()


def elements(dom: Any) -> dict[str, Any]:
    return {el.getAttribute("id"): el for el in dom.getElementsByTagName("*") if el.hasAttribute("id")}


def test_invocation_path_uses_product_slug(portal_module: Callable[[str], ModuleType]) -> None:
    """呼び出し先にAPI識別名を使い、既存商品で識別名が未設定ならUUIDを使う。"""
    client = portal_module("apis.client")
    product = {"id": "52a8193c70c941e894bc12fa4bc92e8a", "slug": "stock-lookup"}
    assert (
        client.invocation_path(product, "sandbox", "finance")
        == "/api/invoke/stock-lookup/sandbox/finance"
    )
    product["slug"] = ""
    assert client.invocation_path(product, "sandbox", "finance") == (
        "/api/invoke/52a8193c70c941e894bc12fa4bc92e8a/sandbox/finance"
    )


def test_chat_product_and_guide_are_linked(portal_module: Callable[[str], ModuleType]) -> None:
    """チャットの候補と操作手順に、対応する商品・ガイドのリンクが付く。"""
    chat = portal_module("components.chat_views")
    _, dom = render(
        chat.show_result,
        {
            "answer": "関連する情報を見つけました",
            "products": [
                {
                    "id": "stock/2026",
                    "name": "在庫照会",
                    "summary": "棚卸",
                    "environments": ["production"],
                }
            ],
            "guides": [
                {"id": "keys", "title": "キー発行", "steps": ["キーを選びます"], "result": "発行済み"}
            ],
        },
    )
    assert [link.getAttribute("href") for link in dom.getElementsByTagName("a")] == [
        "#/api/stock%2F2026",
        "#/guide/keys",
    ]
    assert dom.getElementsByTagName("li")[0].firstChild.data == "キーを選びます"


def test_guide_results_render_matching_cards_only(portal_module: Callable[[str], ModuleType]) -> None:
    """提供者の検索結果で一致したガイドを先頭に表示し、件数を読み上げる。"""
    guide = portal_module("components.guide_views")
    routes = portal_module("routing.screen_registry").screens()
    _, dom = render(
        guide.index,
        {"guide_query": "読み取りだけ許可したい", "guide_role": "提供者"},
        routes,
    )
    by_id = elements(dom)
    cards = by_id["guide-grid"].getElementsByTagName("tr")
    visible = [card for card in cards if not card.hasAttribute("hidden")]
    assert visible[0].getAttribute("id") == "guide-card-operations"
    assert by_id["guide-card-member"].hasAttribute("hidden")
    assert by_id["guide-count"].getAttribute("role") == "status"
    assert by_id["guide-count"].firstChild.data == f"{len(visible)}件"
    assert by_id["guide-empty"].hasAttribute("hidden")


def test_guide_indexes_authorized_screens(portal_module: Callable[[str], ModuleType]) -> None:
    """登録された画面を権限で絞り、実在する入口・操作例・業務目的を掲載する。"""
    guide = portal_module("components.guide_views")
    routes = portal_module("routing.screen_registry").screens()
    user = {
        "allowed_screens": list(routes),
        "metadata_fields": [{"key": "unit", "label": "部署区分", "builtin": False}],
    }
    for allowed in (set(routes), {"catalog", "api/"}, {"api/"}, set()):
        _, dom = render(guide.index, {"me": {**user, "allowed_screens": sorted(allowed)}}, routes)
        by_id = elements(dom)
        for _, path in guide.QUICK_STARTS.values():
            for key in path:
                start = guide.BY_ID[key].start
                links = by_id["lesson-" + key].getElementsByTagName("a")
                hrefs = [link.getAttribute("href") for link in links if link.hasAttribute("href")]
                assert hrefs == ["#/guide/" + key] + (["#/" + start] if start in allowed else []), (
                    "[guide-lesson-permission]"
                )
        rows = by_id["guide-screen-index"].getElementsByTagName("li")
        actual = {row.getAttribute("data-guide-route"): row for row in rows}
        assert set(actual) == allowed
        for route, row in actual.items():
            screen = routes[route]
            assert row.getElementsByTagName("p")[0].firstChild.data == (
                screen.purpose or screen.description
            )
            links = {a.getAttribute("href") for a in row.getElementsByTagName("a")}
            articles = {
                "#/guide/" + guide_entry.id
                for guide_entry in guide.GUIDES
                if any(step.example in screen.examples for step in guide_entry.walkthrough)
            }
            if route == "attributes/":
                destination = {"#/attributes/unit"}
            elif route.endswith("/"):
                destination = {"#/" + screen.parent} if screen.parent in allowed else set()
            else:
                destination = {"#/" + route}
            assert links == destination | articles


def test_guide_reset_restores_role_and_keyboard_focus(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """ガイドの条件をクリアすると全件に戻り、検索欄にフォーカスする。"""
    guide = portal_module("components.guide_views")
    ctx = {"guide_query": "unmatchedXYZ", "guide_role": "提供者"}
    routes = portal_module("routing.screen_registry").screens()
    page, dom = render(guide.index, ctx, routes)
    assert not elements(dom)["guide-empty"].hasAttribute("hidden")
    assert elements(dom)["guide-count"].firstChild.data == "0件"
    query = SimpleNamespace(value=ctx["guide_query"], focus=Mock())
    role = SimpleNamespace(value=ctx["guide_role"])
    nodes = {f"guide-card-{item.id}": SimpleNamespace(hidden=True) for item in guide.GUIDES}
    nodes.update(
        {
            "guide-query": query,
            "guide-role": role,
            "guide-grid": SimpleNamespace(appendChild=Mock()),
            "guide-count": SimpleNamespace(textContent="0件"),
            "guide-empty": SimpleNamespace(hidden=False),
            "guide-clear": SimpleNamespace(hidden=False),
        }
    )
    monkeypatch.setattr(guide, "document", SimpleNamespace(getElementById=nodes.__getitem__))
    clear = next(tag for tag in page.refs.values() if tag.attrs.get("id") == "guide-clear")
    click = next(listener for _, event, listener in clear._added_event_listeners if event == "click")
    event = Mock()
    click(event)

    event.preventDefault.assert_called_once_with()
    assert ctx == {"guide_query": "", "guide_role": "すべて"}
    assert nodes["guide-count"].textContent == f"{len(guide.GUIDES)}件"
    assert nodes["guide-empty"].hidden and nodes["guide-clear"].hidden
    assert all(not nodes[f"guide-card-{item.id}"].hidden for item in guide.GUIDES)
    query.focus.assert_called_once_with()


def test_guide_article_shows_admin_navigation_only_to_admins(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """ユーザー管理の手順は閲覧でき、管理画面へのボタンは管理者にだけ表示する。"""
    guide = portal_module("components.guide_views")
    button, navigate = Mock(), Mock()
    pages = {"members": "ユーザー管理"}
    user = {"admin": False, "owners": [], "leads": []}
    _, dom = render(
        guide.article,
        "member",
        user,
        pages,
        navigate,
        button,
        portal_module("routing.screen_registry").guide_examples(),
    )
    figure = dom.getElementsByTagName("figure")[0]
    assert figure.getElementsByTagName("input")[0].getAttribute("id") == "guide-1-member-email"
    assert "赤枠" in figure.getElementsByTagName("figcaption")[0].firstChild.data
    button.assert_not_called()
    render(
        guide.article,
        "member",
        {**user, "admin": True},
        pages,
        navigate,
        button,
        portal_module("routing.screen_registry").guide_examples(),
    )
    button.assert_called_once_with("「ユーザー管理」を開く", navigate, "members", intent="view")


def test_each_guide_renders_inert_example(portal_module: Callable[[str], ModuleType]) -> None:
    """全手順でサンプルデータから実画面の操作部品を描画し、画面例の内側だけを操作不能にする。"""
    guide = portal_module("components.guide_views")
    registry = portal_module("routing.screen_registry")
    assert set(registry.guide_examples()) == {
        step.example for g in guide.GUIDES for step in g.walkthrough
    }
    pages = {path: screen.title for path, screen in registry.screens().items() if screen.group}
    admin = {"admin": True, "owners": ["sample-owner"], "leads": []}
    for key in guide.BY_ID:
        _, dom = render(
            guide.article,
            key,
            admin,
            pages,
            Mock(),
            portal_module("components.controls").btn,
            registry.guide_examples(),
        )
        figure = dom.getElementsByTagName("figure")[0]
        preview = figure.getElementsByTagName("div")[0]
        assert preview.hasAttribute("inert"), key
        assert any(el.hasAttribute("data-guide-target") for el in preview.getElementsByTagName("*")), key
        assert not figure.getElementsByTagName("img"), key
        assert not figure.hasAttribute("inert") and not figure.parentNode.hasAttribute("inert")
        assert any(
            getattr(button.firstChild, "data", "").endswith("」を開く")
            for button in dom.getElementsByTagName("button")
        ), key


def test_operation_parameter_renders_openapi_default(portal_module: Callable[[str], ModuleType]) -> None:
    """OpenAPIの型定義を参照し、クエリ入力欄に既定値の例を表示する。"""
    api = portal_module("components.api_docs")
    spec = {"components": {"schemas": {"Filters": {"type": "array", "default": ["在庫", "受注"]}}}}
    param = {"in": "query", "name": "filters", "schema": {"$ref": "#/components/schemas/Filters"}}
    _, dom = render(api.input_param, spec, param, "filters")
    assert dom.getElementsByTagName("span")[0].firstChild.data == "filters（query）（任意）"
    assert elements(dom)["filters"].getAttribute("placeholder") == '["在庫","受注"]'


def test_operation_location_encodes_path_and_query_values(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """パスの予約文字をエンコードし、配列とオブジェクトを指定形式で送る。"""
    api = portal_module("components.api_docs")
    params = [
        {"in": "path", "name": "id"},
        {"in": "query", "name": "tag", "schema": {"type": "array"}},
        {
            "in": "query",
            "name": "filter",
            "style": "deepObject",
            "schema": {"type": "object"},
        },
    ]
    location = urlsplit(
        api.build_location({}, "/items/{id}", params, {0: "名/1", 1: '["a","b"]', 2: '{"空":"あり"}'})
    )
    assert location.path == "/items/%E5%90%8D%2F1"
    assert parse_qsl(location.query) == [("tag", "a"), ("tag", "b"), ("filter[空]", "あり")]


def test_operation_location_requires_mandatory_query(portal_module: Callable[[str], ModuleType]) -> None:
    """必須のクエリ入力が空なら、入力項目名を示して送信を止める。"""
    api = portal_module("components.api_docs")
    with pytest.raises(ValueError, match="limit を入力してください"):
        api.build_location({}, "/items", [{"in": "query", "name": "limit", "required": True}], {})


def test_publication_history_shows_release_changes(portal_module: Callable[[str], ModuleType]) -> None:
    """公開履歴の表に版番号・公開日・変更された操作を表示し、空の差分は省く。"""
    history = portal_module("components.product_views").release_history
    _, dom = render(
        history,
        {
            "releases": [
                {
                    "number": 2,
                    "api_version": "1.1.0",
                    "openapi": "3.1.0",
                    "published_at": "2026-11-22T01:12:00Z",
                    "note": "在庫照会を追加",
                    "added": ["GET /stock"],
                    "changed": ["GET /items"],
                    "removed": [],
                }
            ]
        },
    )
    assert not dom.getElementsByTagName("details")
    assert dom.getElementsByTagName("h2")[0].firstChild.data == "公開版の変更履歴"
    row = dom.getElementsByTagName("tbody")[0].getElementsByTagName("tr")[0]
    assert row.getElementsByTagName("th")[0].firstChild.data == "第2版"
    date, version, openapi, changes, note = row.getElementsByTagName("td")
    assert date.getElementsByTagName("time")[0].getAttribute("datetime") == "2026-11-22"
    assert version.firstChild.data == "1.1.0"
    assert openapi.firstChild.data == "3.1.0"
    assert [dt.firstChild.data for dt in changes.getElementsByTagName("dt")] == ["追加", "変更"]
    assert [li.firstChild.data for li in changes.getElementsByTagName("li")] == [
        "GET /stock",
        "GET /items",
    ]
    assert note.firstChild.data == "在庫照会を追加"


def test_login_form_uses_native_labels_and_keyboard_submit(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """ログインフォームに入力ラベルと自動入力の用途を示し、Enterで送信できる。"""
    view = portal_module("components.login_views")
    ctx = {"config": {"client_id": "web", "identity_endpoint": "https://identity.example"}}
    _, dom = render(view.portal_form, ctx, Mock(), Mock(), Mock())
    fields = elements(dom)
    assert fields["login-user"].getAttribute("autocomplete") == "username"
    assert fields["login-password"].getAttribute("autocomplete") == "current-password"
    assert fields["login-password"].getAttribute("type") == "password"
    assert (
        dom.getElementsByTagName("form")[0].getElementsByTagName("button")[0].getAttribute("type")
        == "submit"
    )
    assert [
        label.getElementsByTagName("span")[0].firstChild.data
        for label in dom.getElementsByTagName("label")
    ] == [
        "ユーザー名",
        "パスワード",
    ]


def test_curl_reuses_request_without_exposing_token(portal_module: Callable[[str], ModuleType]) -> None:
    """送信したURL・形式・本文をシェルで再現し、短期トークンは変数で参照する。"""
    import shlex

    api = portal_module("components.api_docs")
    body = """{"item":"O'Reilly","count":2}"""
    url = "https://example.test/api/invoke/stock/sandbox/p/items?a=1&b=2"
    options = {
        "method": "POST",
        "headers": {"Authorization": "Bearer secret", "Content-Type": "application/json"},
        "body": body,
    }
    command = api.curl_command(url, options)
    assert "secret" not in command
    assert shlex.split(command.replace("\\\n", "")) == [
        "curl",
        "--globoff",
        "--request",
        "POST",
        "--url",
        url,
        "--header",
        "Authorization: Bearer ${ACCESS_TOKEN}",
        "--header",
        "Content-Type: application/json",
        "--data-raw",
        body,
    ]


def test_log_search_separates_primary_and_optional_filters(portal_module: Any) -> None:
    """IDと期間は常に表示し、追加条件の値はダイアログを開かず確認できる。"""
    logs = portal_module("components.logs")
    logs.ctx.update(me={"auditor": False}, log_rows=[], access_id="one-request")
    logs.ctx["filters"].update(env="production", status="403")
    _, dom = render(logs.logs_view)
    form = dom.getElementsByTagName("form")[0]
    assert not form.getElementsByTagName("details"), "[log-primary-visible]"
    fields = elements(form)
    assert fields["access-id"].getAttribute("value") == "one-request"
    assert "過去24時間" in fields["f-hours"].toxml()
    dialog = form.getElementsByTagName("dialog")[0]
    assert not dialog.hasAttribute("open"), "[log-optional-dialog]"
    secondary = elements(dialog)
    assert not {"access-id", "f-hours"} & secondary.keys()
    assert secondary["f-env"].tagName == secondary["f-status"].tagName == "select"
    assert all(secondary[key].getAttribute("type") == "hidden" for key in ("f-asset", "f-project")), (
        "[extra-omit-empty] 候補がない条件を一覧に出さない"
    )
    assert "絞り込み中　本番、HTTP 403" in dom.toxml()
    assert "アクセスログをダウンロード" not in form.toxml()
    logs.ctx["dims"] = [{"asset_id": "stock", "name": "在庫", "project": "finance"}]
    _, available = render(logs.logs_view)
    options = elements(available.getElementsByTagName("dialog")[0])
    assert "在庫" in options["f-asset"].toxml() and "finance" in options["f-project"].toxml()
    logs.ctx.update(dims=[])
    logs.ctx["filters"].update(asset="stock", project="finance", status="499")
    _, filtered = render(logs.logs_view)
    applied = elements(filtered.getElementsByTagName("dialog")[0])
    for key, value in (("asset", "stock"), ("project", "finance"), ("status", "499")):
        choices = applied["f-" + key].getElementsByTagName("option")
        assert [
            option.getAttribute("value") for option in choices if option.hasAttribute("selected")
        ] == [value]
    assert "絞り込み中　stock、finance、本番、HTTP 499" in filtered.toxml()


def test_schema_block_preserves_json_tokens(portal_module: Callable[[str], ModuleType]) -> None:
    """参照先のJSONでキーと各値を色分けし、引用符・タグ文字・改行を含む原文を保持する。"""
    docs = portal_module("components.api_docs")
    key = '項目"名'
    value = 'true: "a"\\\n<b>&</b>'
    schema = {key: [value, -1.25e-10, True, False, None, {}, []]}
    _, dom = render(
        docs.schema_block,
        {"components": {"schemas": {"例": schema}}},
        {"$ref": "#/components/schemas/例"},
    )
    block = dom.getElementsByTagName("pre")[0]
    assert json.dumps(schema, ensure_ascii=False, indent=2) == "".join(
        node.data if node.nodeType == node.TEXT_NODE else node.firstChild.data
        for node in block.childNodes
    )
    assert [
        (span.getAttribute("class"), span.firstChild.data) for span in block.getElementsByTagName("span")
    ] == [
        ("json-key", json.dumps(key, ensure_ascii=False)),
        ("json-string", json.dumps(value, ensure_ascii=False)),
        ("json-number", "-1.25e-10"),
        ("json-boolean", "true"),
        ("json-boolean", "false"),
        ("json-null", "null"),
    ]


def test_publication_button_intents(portal_module: Callable[[str], ModuleType]) -> None:
    """公開申請、編集画面への移動、削除、申請取り下げを実際の管理ボタンで区別する。"""
    actions = portal_module("components.listing_detail").publication_actions
    asset = {"id": "sample", "published": False}
    _, dom = render(actions, asset)
    buttons = {
        b.firstChild.data: set(b.getAttribute("class").split())
        for b in dom.getElementsByTagName("button")
    }
    assert buttons == {
        "公開申請する": {"btn", "btn-execute"},
        "内容を編集": {"btn", "btn-view"},
        "APIを削除": {"btn", "btn-danger"},
    }
    _, pending = render(actions, {**asset, "publication_stage": 1})
    area = pending.getElementsByTagName("fieldset")[0]
    withdrawal = area.getElementsByTagName("button")[0]
    assert withdrawal.firstChild.data == "公開申請を取り下げる"
    assert "btn-danger" in withdrawal.getAttribute("class").split()


def test_tag_picker_respects_input_and_policy(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """日本語変換中は確定せず、代表語の候補、重複排除、未登録語の拒否、削除を確認する。"""
    picker = portal_module("components.tag_picker")
    entry = SimpleNamespace(value="棚卸", focus=Mock())
    suggestions: list[Any] = []
    selected: list[Any] = []
    nodes = {
        "catalog-tags": entry,
        "tag-suggestions": SimpleNamespace(
            replaceChildren=suggestions.clear, appendChild=suggestions.append
        ),
        "selected-tags": SimpleNamespace(appendChild=selected.append),
        "tag-status": SimpleNamespace(textContent=""),
    }
    monkeypatch.setattr(
        picker,
        "document",
        SimpleNamespace(
            getElementById=nodes.__getitem__,
            createElement=lambda _: SimpleNamespace(setAttribute=Mock(), tagName="BUTTON"),
        ),
    )
    monkeypatch.setattr(picker, "value", lambda key: entry.value)
    monkeypatch.setattr(picker, "selected_tags", lambda: [tag.value for tag in selected])
    policy = {"definitions": {"在庫": "棚卸 stock", "物流": "配送"}, "allow_custom": False}
    page, _ = render(picker.tag_picker, [], policy)
    listeners = {
        (tag.attrs.get("id"), event): callback
        for tag in page.refs.values()
        for _, event, callback in tag._added_event_listeners
    }
    listeners["catalog-tags", "input"](Mock())
    assert [button.value for button in suggestions] == ["在庫"]
    key = SimpleNamespace(key="Enter", keyCode=229, isComposing=True, preventDefault=Mock())
    listeners["catalog-tags", "keydown"](key)
    key.preventDefault.assert_not_called()
    listeners["tag-suggestions", "click"](SimpleNamespace(target=suggestions[0]))
    assert not suggestions and entry.value == ""
    assert [button.value for button in selected] == ["在庫"]
    key.keyCode, key.isComposing = 13, False
    for text in ("在庫", "未登録"):
        entry.value = text
        listeners["catalog-tags", "keydown"](key)
    assert entry.value == "未登録" and "辞書" in nodes["tag-status"].textContent
    assert [button.value for button in selected] == ["在庫"]
    selected[0].remove = selected.clear
    listeners["selected-tags", "click"](SimpleNamespace(target=selected[0]))
    assert not selected
    for text in ("在" * 41, ",".join(map(str, range(21)))):
        with pytest.raises(picker.client.FieldError, match="40文字"):
            picker.merged_tags(text, {"allow_custom": True}, [])


def test_generate_tags_before_save(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """現在の入力だけを分類し、手入力・重複・20件の上限を尊重してフォームに追加する。"""
    picker = portal_module("components.tag_picker")
    entry = SimpleNamespace(value="")
    status = SimpleNamespace(textContent="", isConnected=True)
    selected: list[Any] = []
    nodes = {
        "name": SimpleNamespace(value=""),
        "summary": SimpleNamespace(value=""),
        "spec": SimpleNamespace(value=""),
        "spec-file": SimpleNamespace(files=SimpleNamespace(length=0)),
        "catalog-tags": entry,
        "tag-status": status,
        "selected-tags": SimpleNamespace(appendChild=selected.append),
        "tag-suggestions": SimpleNamespace(replaceChildren=Mock()),
    }
    monkeypatch.setattr(
        picker,
        "document",
        SimpleNamespace(
            getElementById=nodes.__getitem__,
            createElement=lambda _: SimpleNamespace(setAttribute=Mock()),
        ),
    )
    monkeypatch.setattr(picker, "value", lambda key: nodes[key].value)
    monkeypatch.setattr(picker, "selected_tags", lambda: [chip.value for chip in selected])
    trigger = Mock()
    monkeypatch.setattr(picker, "btn", trigger)
    editor = picker.DefinitionEditor()
    render(picker.tag_picker, [], {}, editor)
    _, generate, definition = trigger.call_args.args
    api = AsyncMock(return_value=["在庫", "物流"])
    monkeypatch.setattr(picker.products, "preview_tags", api)
    asyncio.run(generate(definition))
    api.assert_not_awaited()
    assert "入力してください" in status.textContent
    nodes["summary"].value = "倉庫"
    entry.value = "物流"
    asyncio.run(generate(definition))
    api.assert_awaited_once_with("", "倉庫", "", False)
    assert [chip.value for chip in selected] == ["在庫"] and entry.value == "物流"
    asyncio.run(generate(definition))
    assert "入力済み" in status.textContent
    api.return_value = []
    asyncio.run(generate(definition))
    assert "一致するタグはありません" in status.textContent
    selected.extend(SimpleNamespace(value=str(i)) for i in range(17))
    api.return_value = ["新規1", "新規2"]
    asyncio.run(generate(definition))
    assert selected[-1].value == "新規1" and "上限" in status.textContent

    async def delayed(*args: Any) -> list[str]:
        editor.revision += 1
        return ["古い候補"]

    api.side_effect = delayed
    asyncio.run(generate(definition))
    assert "入力内容が変わりました" in status.textContent
    assert "古い候補" not in [chip.value for chip in selected]


def test_published_api_reference_distinguishes_example_and_suspension(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """停止中のAPIでも仕様だけを閲覧でき、未対応メソッドや模擬応答例なしを識別できる。"""
    docs = portal_module("components.api_docs")
    response = {
        "description": "結果説明",
        "content": {"application/json": {"schema": {"type": "string"}}},
    }
    op = {
        "description": "操作説明",
        "responses": {"200": response, "x-note": {"description": "非公開の拡張"}},
    }
    asset = {
        "id": "stock",
        "name": "在庫",
        "published": True,
        "suspended": True,
        "spec": {
            "info": {"description": "全体説明"},
            "paths": {"/items": {"get": op, "trace": op}},
        },
    }
    _, dom = render(lambda: docs.view(asset, [], [], subject="person", personal_project="one"))
    output = dom.toxml()
    for label in (
        "全体説明",
        "操作説明",
        "結果説明",
        "この形式の応答例は仕様に登録されていません。",
        "このAPIは一時停止中です。",
    ):
        assert label in output
    assert "非公開の拡張" not in output
