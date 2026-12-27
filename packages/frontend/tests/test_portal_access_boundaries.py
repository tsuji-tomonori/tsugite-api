"""画面の認証、権限変更、利用申請とAPI実行の境界条件を検証する。"""

import asyncio
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from test_components import render
from test_required_people_support import Module, content


def test_admin_role_changes_respect_confirmation_and_actor(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, record_property: Callable[[str, str], None]
) -> None:
    """管理権限の変更を取り消せ、本人の剥奪時はカタログへ、他人の変更時は最新の一覧に戻る。"""
    page = portal_module("actions.members")
    write, go, reload = AsyncMock(), AsyncMock(), AsyncMock()
    confirm = Mock(side_effect=[False, True, True])
    monkeypatch.setattr(page, "window", SimpleNamespace(confirm=confirm))
    monkeypatch.setattr(page.organization_api, "set_admin_role", write)
    monkeypatch.setattr(page, "load", reload)
    monkeypatch.setattr(page, "go", go)
    page.ctx["me"] = {"subject": "self"}
    person = {"subject": "self", "username": "管理者", "admin": True}
    asyncio.run(page.change_admin_role(person))
    write.assert_not_awaited()
    asyncio.run(page.change_admin_role(person))
    write.assert_awaited_once_with("self", False)
    go.assert_awaited_once_with("catalog")
    reload.assert_not_awaited()
    asyncio.run(page.change_admin_role({"subject": "other", "username": "利用者"}))
    write.assert_awaited_with("other", True)
    reload.assert_awaited_once()
    assert "付与" in page.ctx["message"]
    assert go.await_args is not None
    record_property(
        "observation",
        f"本人の権限剥奪後は{go.await_args.args[0]}へ遷移。他人への付与結果：{page.ctx['message']}",
    )


def test_incomplete_invitation_is_never_submitted(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """招待対象のメールアドレスと氏名を順に要求し、入力不足の招待を送信しない。"""
    page = portal_module("actions.members")
    form = {"member-email": "", "member-full-name": ""}
    send = AsyncMock()
    monkeypatch.setattr(page, "value", form.get)
    monkeypatch.setattr(page.organization_api, "add_member", send)
    with pytest.raises(page.client.InputError, match="メールアドレス"):
        asyncio.run(page.member_add())
    form["member-email"] = "reader@example.invalid"
    with pytest.raises(page.client.InputError, match="氏名"):
        asyncio.run(page.member_add())
    send.assert_not_awaited()


def test_personal_grant_cannot_be_requested_for_whole_project(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """利用目的を必須にし、個人用ワークスペースの権限をプロジェクト共有で申請できない。"""
    page = portal_module("actions.application")
    fields = {"reason": "", "project": "private", "grant-kind": "shared"}
    page.ctx["me"] = {"personal_project": "private"}
    send = AsyncMock()
    monkeypatch.setattr(page, "value", fields.get)
    monkeypatch.setattr(page.access_api, "apply", send)
    with pytest.raises(page.client.FieldError) as missing:
        asyncio.run(page.apply({"id": "stock"}))
    assert set(missing.value.fields) == {"reason"}
    fields["reason"] = "在庫確認"
    with pytest.raises(page.client.FieldError) as shared:
        asyncio.run(page.apply({"id": "stock"}))
    assert set(shared.value.fields) == {"grant-kind"}
    send.assert_not_awaited()


def test_publication_review_only_submits_confirmed_stage(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """理由なし・却下取消では送信せず、確定時に現在の承認段階と版を添えて詳細を更新する。"""
    page = portal_module("actions.listing_data")
    send, reload = AsyncMock(), AsyncMock()
    fields = {"detail-reason": "", "publication-node-stock": "2"}
    asset = {"id": "stock", "revision": 7, "reviewable": True}
    monkeypatch.setattr(page, "value", fields.get)
    monkeypatch.setattr(
        portal_module("js").window, "prompt", Mock(side_effect=[None, "確認後の理由"]), raising=False
    )
    monkeypatch.setattr(page.products_api, "decide_publication", send)
    monkeypatch.setattr(page, "load", reload)
    with pytest.raises(page.client.FieldError, match="公開判断の理由"):
        asyncio.run(page.review_publication(asset, False, "detail-reason"))
    fields["detail-reason"] = "提供条件を再確認"
    asyncio.run(page.review_publication(asset, False, "detail-reason"))
    assert page.ctx["keep_form"]
    send.assert_not_awaited()
    asyncio.run(page.review_publication(asset, False, "detail-reason"))
    send.assert_awaited_once_with(
        "stock", {"node": 2, "revision": 7, "approved": False, "reason": "確認後の理由"}
    )
    reload.assert_awaited_once()


def test_login_recovers_after_password_reset_and_mfa_completion_failure(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """パスワード再設定が必要なら再設定画面へ進み、認証アプリ確認後の通信失敗ではコードを再使用しない。"""
    auth = portal_module("apis.portal_auth")
    flow = auth.PortalLogin({"client_id": "screen", "identity_endpoint": "/identity"})
    flow.call = AsyncMock(side_effect=auth.LoginError("PasswordResetRequiredException"))
    with pytest.raises(auth.client.InputError, match="再設定"):
        asyncio.run(flow.submit(username="worker", password="expired"))
    assert flow.step == "forgot"
    flow.step, flow.session = "setup", "setup-session"
    flow.call = AsyncMock(
        side_effect=[
            {"Status": "SUCCESS", "Session": "confirmed"},
            ValueError("通信失敗"),
            {"AuthenticationResult": {"RefreshToken": "fixture"}},
        ]
    )
    open_session = AsyncMock(return_value="browser-access")
    monkeypatch.setattr(auth.client, "open_browser_session", open_session)
    with pytest.raises(ValueError, match="通信失敗"):
        asyncio.run(flow.submit(code="123456"))
    assert flow.step == "finish_setup" and flow.secret is None
    assert asyncio.run(flow.submit()) == "browser-access"
    assert [item.args[0] for item in flow.call.await_args_list] == [
        "VerifySoftwareToken",
        "RespondToAuthChallenge",
        "RespondToAuthChallenge",
    ]
    open_session.assert_awaited_once_with("fixture")
    flow.step = "unknown"
    with pytest.raises(auth.LoginError):
        asyncio.run(flow.submit())


def test_logout_cancellation_and_hosted_signout(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """編集破棄を取り消すとログインを保持し、確定時はCookie終了後にホスト型ログアウトへ遷移する。"""
    page = portal_module("runtime.portal_session")
    store, window = Mock(), Mock()
    store.getItem.return_value = None
    window.location.origin = "https://portal.example"
    page.ctx["config"] = {"demo": False, "domain": "https://identity.example", "client_id": "screen"}
    monkeypatch.setattr(page, "window", window)
    monkeypatch.setattr(page, "can_leave", Mock(side_effect=[False, True]))
    monkeypatch.setattr(page.client, "store", store)
    close = AsyncMock()
    monkeypatch.setattr(page.client, "api", close)
    go = AsyncMock()
    monkeypatch.setattr(page, "go", go)
    asyncio.run(page.logout())
    store.removeItem.assert_not_called()
    close.assert_not_awaited()
    asyncio.run(page.logout())
    close.assert_awaited_once_with("/auth/session", "DELETE")
    go.assert_awaited_once_with("home")
    window.location.assign.assert_called_once_with(
        "https://identity.example/logout?client_id=screen&logout_uri=https%3A%2F%2Fportal.example%2F"
    )


def test_console_hides_execution_for_ineligible_operations(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """承認済み商品がない場合、停止中の場合、許可された操作がない場合、選択が失効した場合に実行欄を出さない。"""
    page = portal_module("components.console")
    tags = MagicMock()
    execute = Mock()
    monkeypatch.setattr(page, "t", tags)
    monkeypatch.setattr(page, "select", Mock())
    monkeypatch.setattr(page.request_history, "favorite_control", Mock())
    monkeypatch.setattr(page.api_docs, "try_operation", execute)
    page.ctx.update(console_rights=[], console_asset=None, console_operation=None)
    page.approved_view()
    tags.p.assert_called_with("利用が承認されたAPIはありません。")
    page.ctx["console_rights"] = [{"asset_id": "stock", "asset_name": "在庫"}]
    page.approved_view()
    asset = {"id": "stock", "suspended": True, "spec": {"paths": {"/stock": {"get": {}}}}}
    page.ctx["console_asset"] = asset
    page.approved_view()
    tags.p.assert_called_with("このAPIは一時停止中です。")
    asset.update(suspended=False, allowed_operations=[])
    page.approved_view()
    tags.p.assert_called_with("このAPIで実行できる操作はありません。")
    asset["allowed_operations"] = ["GET /stock"]
    page.ctx["console_operation"] = "POST /stock"
    page.approved_view()
    tags.p.assert_called_with("選択した操作は現在利用できません。商品を選び直してください。")
    execute.assert_not_called()


def test_binding_list_filters_users_and_deduplicates_grants(portal_module: Module) -> None:
    """共有先に本人が含まれるキーだけを候補にし、同じ環境の承認が重複しても一件だけ表示する。"""
    docs = portal_module("components.api_docs")
    key = {
        "id": "shared",
        "kind": "shared",
        "name": "共有",
        "mode": "app",
        "project": "finance",
        "users": ["alice"],
    }
    grant = {"asset_id": "stock", "status": "approved", "project": "finance", "environment": "sandbox"}
    keys = [dict(key, id="another", users=["bob"]), key]
    choices = docs.available_bindings("stock", [grant, dict(grant)], keys, "alice")
    assert len(choices) == 1
    assert choices[0][:3] == (key, "sandbox", "finance")
    assert docs.available_bindings("stock", [dict(grant, subject="alice")], keys, "alice") == []


def test_history_rechecks_current_project_and_environment(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """同じ商品の別環境や失効済みの権限を履歴から除き、承認中の商品と手入力の履歴を復元できる。"""
    view = portal_module("components.request_history")
    monkeypatch.setattr(view, "local_time", str)
    entry = {
        "id": "valid",
        "asset": "stock",
        "env": "sandbox",
        "project": "finance",
        "operation": "GET /items",
        "at": "now",
        "status": 200,
    }
    rows = [
        entry,
        dict(entry, id="wrong-env", env="production"),
        dict(entry, id="other-team", project="sales"),
    ]
    monkeypatch.setattr(view, "records", lambda name: rows)
    view.ctx["console_rights"] = []
    view.ctx["me"] = {"allowed_screens": ["console", "console-history"]}
    empty = render(view.history_view)[1]
    tabs = render(portal_module("components.work_tabs").section_tabs, "console-history", "")[1]
    assert [(content(link), link.getAttribute("href")) for link in tabs.getElementsByTagName("a")] == [
        ("承認済みAPI", "#/console"),
        ("URL直接入力", "#/console?mode=direct"),
        ("実行履歴", "#/console-history"),
    ]
    assert "実行履歴はありません。" in content(empty)
    assert not empty.getElementsByTagName("table")
    rows.append(
        {
            "id": "manual",
            "url": "https://example.test/orders",
            "method": "GET",
            "at": "now",
            "status": 200,
        }
    )
    view.ctx["console_rights"] = [
        {"asset_id": "stock", "environment": "sandbox", "project": "finance", "asset_name": "在庫"}
    ]
    table = render(view.history_view)[1].getElementsByTagName("table")[0]
    assert [link.getAttribute("href") for link in table.getElementsByTagName("a")] == [
        "#/console?history=valid",
        "#/console?history=manual",
    ]
    first, second = table.getElementsByTagName("tbody")[0].getElementsByTagName("tr")
    assert "在庫" in content(first) and "GET /items" in content(first) and "検証" in content(first)
    assert "GET https://example.test/orders" in content(second)
    assert "HTTP 200" in content(first)
    badge = first.getElementsByTagName("span")[-1]
    assert set(badge.getAttribute("class").split()) == {"status-chip", "approved"}
    assert 'class="product-symbol"' in first.toxml()
    rows[0]["status"] = 403
    rows[-1]["status"] = None
    changed = render(view.history_view)[1].getElementsByTagName("tbody")[0]
    first, second = changed.getElementsByTagName("tr")
    badge = first.getElementsByTagName("span")[-1]
    assert "HTTP 403" in content(first)
    assert set(badge.getAttribute("class").split()) == {"status-chip", "rejected"}, "[history-result]"
    assert "未確認" in content(second) and "approved" not in second.toxml()


def test_manual_key_and_request_history_consent(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """消えたキーを選んだ場合は送信を止め、履歴の同意に応じクエリと本文だけを保存し、長い応答の表示を制限する。"""
    page = portal_module("components.manual_request")
    fields = {
        "url": "https://example.test/orders?item=1",
        "method": "POST",
        "headers": "X-Client: trial",
        "body": "入力値",
        "key": "gone",
    }
    page.ctx.update(me={"subject": "alice"}, manual_keys={})
    retain = False
    document = SimpleNamespace(
        getElementById=lambda key: SimpleNamespace(value=fields.get(key[7:], ""), checked=retain)
    )
    monkeypatch.setattr(page, "document", document)
    monkeypatch.setattr(
        page, "window", SimpleNamespace(location=SimpleNamespace(origin="https://portal.example"))
    )
    select_key, remember = AsyncMock(), Mock()
    fetch = AsyncMock(
        return_value=SimpleNamespace(status=200, string=AsyncMock(return_value="x" * 12001))
    )
    monkeypatch.setattr(page, "apply_key", select_key)
    monkeypatch.setattr(page, "remember", remember)
    monkeypatch.setattr(page, "fetch", fetch)
    button, output = Mock(), Mock()
    asyncio.run(page.send(button, output))
    assert "選び直して" in output.textContent and not button.disabled
    select_key.assert_not_awaited()
    fetch.assert_not_awaited()
    fields["key"] = ""
    asyncio.run(page.send(button, output))
    remember.assert_called_once_with(
        {"url": "https://example.test/orders", "method": "POST", "status": 200, "draft": {"body": ""}},
        "alice",
    )
    assert output.textContent == "HTTP 200\n" + "x" * 12000 + "\n（先頭12,000文字まで表示）"
    retain = True
    fields["url"] = "https://portal.example/api/invoke/stock/sandbox/finance/items?item=1"
    page.ctx["manual_keys"] = {"mine": {"id": "mine"}}
    fields["key"] = "mine"
    asyncio.run(page.send(button, output))
    select_key.assert_awaited_once()
    remember.assert_called_with(
        {"url": fields["url"], "method": "POST", "status": 200, "draft": {"body": "入力値"}}, "alice"
    )


def test_openapi_execution_keeps_declared_parameter_shape(portal_module: Module) -> None:
    """配列パスを展開し、送信対象外のヘッダーと省略可能な値を除外し、未定義や非対応のパスを送信前に拒否する。"""
    docs = portal_module("components.api_docs")
    path = "/items/{ids}"
    params: list[dict[str, Any]] = [
        {"name": "ids", "in": "path", "schema": {"type": "array"}},
        {"name": "ignored", "in": "header"},
        {"name": "optional", "in": "query"},
    ]
    assert docs.build_location({}, path, params, {0: '["A","B"]', 1: "ignored"}) == "/items/A,B"
    with pytest.raises(docs.client.InputError, match="simple"):
        docs.build_location({}, path, [dict(params[0], style="label")], {0: '["A"]'})
    with pytest.raises(docs.client.InputError, match="仕様に定義"):
        docs.build_location({}, path, [], {})
    assert docs.type_name({}, {"oneOf": [{"type": "number"}, {"type": "string"}]}) == "oneOf"


def test_openapi_response_media_skips_empty_definitions(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """有効な応答スキーマだけを表示し、真偽形式では無制限と禁止を区別する。"""
    docs = portal_module("components.api_docs")
    block = Mock()
    monkeypatch.setattr(docs, "schema_block", block)
    monkeypatch.setattr(docs, "t", MagicMock())
    docs.media_docs({}, {"application/json": {"schema": False}, "text/plain": {}, "unspecified": None})
    block.assert_called_once_with({}, False)
    assert docs.type_name({}, True) == "任意"
    assert docs.type_name({}, False) == "許可なし"
