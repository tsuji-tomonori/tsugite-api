"""通知・利用上限・操作履歴とユーザー管理を、ポータルの利用手順と各APIの公開契約から検証する。"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import render
from test_required_people_support import Module, Record, content, member, person, row_with


def target() -> Record:
    return {
        "asset_id": "inventory",
        "name": "在庫照会",
        "project": "stock",
        "project_label": "在庫管理",
        "id": "inventory/stock/sandbox",
        "environment": "sandbox",
    }


def test_recipient_reads_notice(portal_module: Module) -> None:
    """受信者は通知の件名と本文を確認し、未読の通知だけを既読にできる。"""
    ui = portal_module("runtime.portal_ui")
    notices = portal_module("components.notifications")
    item = {"project": "stock", "sender": "運用窓口", "at": "2026-04-07T03:08:09Z"}
    ui.ctx.update(
        me=member(),
        notice_offset=0,
        targets=[],
        notices={
            "unread": 1,
            "items": [
                dict(item, id="new", title="利用再開", body="出庫処理を再開しました", unread=True),
                dict(item, id="old", title="事前告知", body="定期点検の予定", unread=False),
            ],
        },
    )
    dom = render(notices.notices_view)[1]
    unread = row_with(dom, "利用再開")
    read = row_with(dom, "事前告知")
    assert "出庫処理を再開しました" in content(unread)
    assert "未読" in content(unread) and "既読" in content(read)
    assert any("既読" in content(el) for el in unread.getElementsByTagName("button"))
    assert all("既読" not in content(el) for el in read.getElementsByTagName("button"))


@pytest.mark.parametrize(
    ("admin", "provider", "expected"),
    [
        pytest.param(
            True,
            False,
            "全利用者（所属プロジェクトを問わない）",
            id="admin",
            marks=pytest.mark.case_detail("管理者は全体または指定した所属先を選べる"),
        ),
        pytest.param(
            False,
            True,
            "在庫照会",
            id="provider",
            marks=pytest.mark.case_detail("提供者は申請元を宛先に選べる"),
        ),
    ],
)
def test_sender_audiences(portal_module: Module, admin: bool, provider: bool, expected: str) -> None:
    """通知送信フォームは送信者の役割に合う宛先と件名・本文の入力欄を表示する。"""
    notices = portal_module("components.notifications")
    dom = render(
        notices.notice_form, member(admin=admin, provider=provider), [("target", "在庫照会・在庫管理")]
    )[1]
    assert any(expected in content(o) for o in dom.getElementsByTagName("option"))
    assert dom.getElementsByTagName("textarea")
    assert any("送信" in content(node) for node in dom.getElementsByTagName("button"))


def test_alert_rule_table(portal_module: Module) -> None:
    """利用上限の表には対象API・環境・プロジェクトと通知のみか停止つきかを表示する。"""
    ui = portal_module("runtime.portal_ui")
    alerts = portal_module("components.alerts")
    ui.ctx.update(
        targets=[target()],
        rules=[
            dict(target(), minutes=15, threshold=37, calls=21, stop=False, enabled=True),
            dict(target(), name="配送照会", minutes=60, threshold=71, calls=69, stop=True, enabled=True),
        ],
    )
    dom = render(alerts.alerts_view)[1]
    meters = dom.getElementsByTagName("progress")
    assert [(bar.getAttribute("value"), bar.getAttribute("max")) for bar in meters] == [
        ("21", "37"),
        ("69", "71"),
    ], "[quota-progress-values]"
    notify_only = content(row_with(dom, "在庫照会"))
    stopping = content(row_with(dom, "配送照会"))
    for text in ("stock", "検証", "15分", "37件", "21件", "通知"):
        assert text in notify_only
    assert "停止" not in notify_only
    for text in ("60分", "71件", "69件", "停止"):
        assert text in stopping


def test_alert_period_release_requires_an_enabled_reached_stop(portal_module: Module) -> None:
    """UTC終了時刻を使い、停止しない設定や終了時刻がない旧応答を解除予定と扱わない。"""
    ui = portal_module("runtime.portal_ui")
    alerts = portal_module("components.alerts")
    baseline = dict(
        target(),
        window_ends_at_utc="2026-12-20T00:05:00Z",
        minutes=5,
        enabled=True,
        stop=True,
        calls=2,
        threshold=2,
    )

    def row(overrides: Record) -> str:
        ui.ctx.update(targets=[target()], rules=[{**baseline, **overrides}])
        return content(row_with(render(alerts.alerts_view)[1], "在庫照会"))

    active = row({})
    assert "2026-12-20 00:00:00 UTC ～ 2026-12-20 00:05:00 UTC" in active
    assert "この個別上限による解除予定：2026-12-20 00:05:00 UTC" in active
    for inactive in ({"enabled": False}, {"stop": False}, {"calls": 1}, {"window_ends_at_utc": None}):
        view = row(inactive)
        assert "5分" in view and "解除予定" not in view


@pytest.mark.parametrize(
    ("action", "stop", "enabled"),
    [
        pytest.param(
            "notify",
            False,
            True,
            id="notify",
            marks=pytest.mark.case_detail("通知のみのルールを保存する"),
        ),
        pytest.param(
            "stop",
            True,
            True,
            id="stop",
            marks=pytest.mark.case_detail("到達後は利用を止めるルールを保存する"),
        ),
        pytest.param(
            "off", False, False, id="off", marks=pytest.mark.case_detail("指定したルールを無効にする")
        ),
    ],
)
def test_save_alert(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, action: str, stop: bool, enabled: bool
) -> None:
    """利用上限を保存すると選択したAPI・環境・プロジェクトの件数、期間と動作を送る。"""
    actions = portal_module("actions.alerts")
    activity = portal_module("apis.activity")
    ui = portal_module("runtime.portal_ui")
    ui.ctx.update(targets=[target()], me=member(admin=True))
    values = {
        "alert-target": "inventory/stock/sandbox",
        "alert-action": action,
        "alert-minutes": "15",
        "alert-threshold": "37",
    }
    monkeypatch.setattr(actions, "value", values.__getitem__)
    submit = AsyncMock(return_value={"id": "rule"})
    monkeypatch.setattr(activity, "save_alert", submit)
    monkeypatch.setattr(actions, "go", AsyncMock())
    asyncio.run(actions.save_alert())
    assert submit.await_args is not None
    body = submit.await_args.args[0]
    assert body == {
        "asset_id": "inventory",
        "project": "stock",
        "environment": "sandbox",
        "minutes": 15,
        "threshold": 37,
        "stop": stop,
        "enabled": enabled,
    }


def test_audit_row_contains_correlation(portal_module: Module) -> None:
    """監査担当は業務操作の対象と判断理由、記録日時、リクエストIDを同じ行で照合できる。"""
    ui = portal_module("runtime.portal_ui")
    audit = portal_module("components.audit")
    ui.ctx.update(
        audit_id="",
        audit_action="",
        audit_offset=0,
        rows=[
            {
                "action": "approve",
                "at": "2026-04-07T03:08:09Z",
                "actor": "owner-22",
                "project": "stock",
                "owner": "supply",
                "asset_id": "inventory",
                "environment": "production",
                "detail": "確認済み",
                "request_id": "trace-441",
                "target_subject": None,
            },
        ],
    )
    dom = render(audit.audit_view)[1]
    row = content(row_with(dom, "trace-441"))
    for text in ("2026-04-07", "承認", "owner-22", "stock", "supply", "inventory", "本番", "確認済み"):
        assert text in row
    assert any("ダウンロード" in content(button) for button in dom.getElementsByTagName("button"))


def test_member_directory_and_invitation(portal_module: Module) -> None:
    """管理者は登録済み利用者の名前・所属を確認し、氏名と表示名を添えて招待できる。"""
    ui = portal_module("runtime.portal_ui")
    view = portal_module("components.members")
    registered = dict(
        person("u-2", "hayashi", "mail@example.test", "林明", "棚卸窓口"),
        role="consumer",
        project="stock",
        deleted=False,
    )
    ui.ctx.update(
        me=member(admin=True), members={"items": [registered], "next": "", "projects": ["stock"]}
    )
    dom = render(view.members_view)[1]
    row = content(row_with(dom, "mail@example.test"))
    for text in ("hayashi", "林明", "棚卸窓口", "stock"):
        assert text in row
    assert [item.getAttribute("id") for item in dom.getElementsByTagName("input")] == ["member-prefix"]
    form = render(view.invite_form, ["stock"])[1]
    ids = {el.getAttribute("id") for el in form.getElementsByTagName("input")}
    assert {"member-email", "member-full-name", "member-display-name"} <= ids


@pytest.mark.parametrize(
    ("admin", "destination", "expected_project", "expected_asset"),
    [
        pytest.param(
            True,
            "stock",
            "stock",
            "",
            id="manager",
            marks=pytest.mark.case_detail("管理者が選択した所属先に件名と本文を配信する"),
        ),
        pytest.param(
            True,
            "*",
            "*",
            "",
            id="global",
            marks=pytest.mark.case_detail("管理者は全体への送信結果に商品の名前を含めない"),
        ),
        pytest.param(
            False,
            "inventory/stock/sandbox",
            "stock",
            "inventory",
            id="provider",
            marks=pytest.mark.case_detail("提供者は選んだAPIの申請元に案内を配信する"),
        ),
    ],
)
def test_send_notice_to_selected_audience(
    portal_module: Module,
    monkeypatch: pytest.MonkeyPatch,
    admin: bool,
    destination: str,
    expected_project: str,
    expected_asset: str,
) -> None:
    """通知送信時に件名・本文と選んだ配信対象をその役割で指定できる形にして送信する。"""
    actions = portal_module("actions.notifications")
    service = portal_module("apis.messages")
    ui = portal_module("runtime.portal_ui")
    ui.ctx.update(me=member(admin=admin, provider=not admin), targets=[target()])
    form = {
        "notify-project": destination,
        "notify-target": destination,
        "notify-title": "点検日",
        "notify-body": "日曜に点検します",
    }
    monkeypatch.setattr(actions, "value", form.__getitem__)
    send = AsyncMock(return_value={"id": "notice-1"})
    monkeypatch.setattr(service, "notice", send)
    monkeypatch.setattr(actions, "go", AsyncMock())
    asyncio.run(actions.send_notice())
    assert send.await_args is not None
    body = send.await_args.args[0]
    assert body["title"] == "点検日" and body["body"] == "日曜に点検します"
    assert body["project"] == expected_project and body.get("asset_id", "") == expected_asset
    actions.go.assert_awaited_once_with("notifications")
    assert ui.ctx["message"] == "通知を送信しました"
    ui.ctx["notices"] = {"items": []}
    view = portal_module("components.notifications")
    receipt = content(render(view.notices_view)[1])
    expected_scope = "全利用者（所属プロジェクトを問わない）" if destination == "*" else "在庫管理"
    assert "通知ID notice-1" in receipt and f"配信範囲：{expected_scope}" in receipt
    assert ("商品：在庫照会" in receipt) == bool(expected_asset)
    ui.ctx["me"] = {**ui.ctx["me"], "subject": "another-synthetic-viewer"}
    assert "通知ID notice-1" not in content(render(view.notices_view)[1])


def test_read_and_change_notice_page(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> None:
    """未読の通知を既読にすると通知一覧を再取得し、次ページの取得位置を更新できる。"""
    actions = portal_module("actions.notifications")
    service = portal_module("apis.messages")
    page = portal_module("pages.tasks.notifications")
    ui = portal_module("runtime.portal_ui")
    ui.ctx.update(me=member(), notice_offset=0)
    read = AsyncMock(return_value={})
    get = AsyncMock(return_value={"unread": 0, "items": []})
    monkeypatch.setattr(service, "read", read)
    monkeypatch.setattr(service, "notices", get)
    monkeypatch.setattr(actions, "load", lambda: page.load_notices("notifications"))
    asyncio.run(actions.read_notice("notice-1"))
    read.assert_awaited_once_with("notice-1")
    asyncio.run(actions.more_notices(20))
    get.assert_awaited_with(20)
    assert ui.ctx["notices"]["unread"] == 0


def test_invite_and_show_members(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> None:
    """管理者が招待を確定すると、指定した氏名・表示名・所属で登録し名簿を再取得する。"""
    actions = portal_module("actions.members")
    service = portal_module("apis.organization")
    page = portal_module("pages.organization.members")
    ui = portal_module("runtime.portal_ui")
    ui.ctx.update(me=member(admin=True), member_cursor="")
    invited = person("u-2", "qa", "u2@example.test", "林明", "品質担当")
    form = {
        "member-email": "u2@example.test",
        "member-full-name": "林明",
        "member-display-name": "品質担当",
        "member-project": "stock",
    }
    monkeypatch.setattr(actions, "value", form.__getitem__)
    invite = AsyncMock(return_value=invited)
    monkeypatch.setattr(service, "add_member", invite)
    get = AsyncMock(
        return_value={
            "items": [dict(invited, role="consumer", project="stock")],
            "next": "",
            "projects": ["stock"],
        }
    )
    monkeypatch.setattr(service, "members", get)
    monkeypatch.setattr(actions, "go", page.load_members)
    asyncio.run(actions.member_add())
    invite.assert_awaited_once_with(
        {
            "email": "u2@example.test",
            "full_name": "林明",
            "display_name": "品質担当",
            "project": "stock",
        }
    )
    dom = render(portal_module("components.members").members_view)[1]
    assert "品質担当" in content(row_with(dom, "u2@example.test"))


@pytest.mark.parametrize(
    "confirm",
    [
        pytest.param(
            True,
            id="remove",
            marks=pytest.mark.case_detail("在籍終了を確定すると選択した利用者を削除する"),
        ),
        pytest.param(
            False, id="cancel", marks=pytest.mark.case_detail("削除を取りやめると利用者を残す")
        ),
    ],
)
def test_confirm_member_removal(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, confirm: bool
) -> None:
    """管理者が画面内で確認した場合だけ、選択した対象者の在籍終了を反映する。"""
    actions = portal_module("actions.members")
    view = portal_module("components.members")
    service = portal_module("apis.organization")
    row = person("former", "suzuki", "former@example.test")
    view.ctx["managed_member"] = row
    monkeypatch.setattr(actions, "route", lambda: "members/manage/former")
    monkeypatch.setattr(actions, "go", AsyncMock())
    delete = AsyncMock(return_value={})
    monkeypatch.setattr(service, "remove_member", delete)
    opened = SimpleNamespace(open=True, close=Mock())
    nodes = {"member-remove-dialog": opened, "member-remove-open": SimpleNamespace(focus=Mock())}
    monkeypatch.setattr(view, "document", SimpleNamespace(getElementById=nodes.__getitem__))
    submitted = Mock()
    monkeypatch.setattr(view, "action", lambda fn, *args: submitted)
    page, dom = render(view.member_remove_dialog, row)
    body = content(dom)
    assert "suzuki" in body
    assert "発行済みの個人トークンも使えなくなります。" in body
    assert "既存の利用権は復元されません" in body
    events = {
        (tag.attrs.get("id"), event): callback
        for tag in page.refs.values()
        for _, event, callback in tag._added_event_listeners
    }
    signal = Mock()
    opened.open = False
    events["member-remove-form", "submit"](signal)
    submitted.assert_not_called()
    opened.open = True
    view.ctx["busy"] = True
    events["member-remove-form", "submit"](signal)
    events["member-remove-cancel", "click"](signal)
    submitted.assert_not_called()
    opened.close.assert_not_called()
    view.ctx["busy"] = False
    view.ctx["managed_member"] = {"subject": "another"}
    events["member-remove-form", "submit"](signal)
    submitted.assert_not_called()
    view.ctx["managed_member"] = row
    if confirm:
        events["member-remove-form", "submit"](signal)
        submitted.assert_called_once_with(signal)
        asyncio.run(actions.member_remove(row))
        delete.assert_awaited_once_with("former")
    else:
        events["member-remove-cancel", "click"](signal)
        opened.close.assert_called_once()
        nodes["member-remove-open"].focus.assert_called_once()
        submitted.assert_not_called()
        delete.assert_not_awaited()


def test_identify_members_without_optional_names(portal_module: Module) -> None:
    """氏名のない利用者もログイン名とメールで識別でき、所属プロジェクトを確認できる。"""
    ui = portal_module("runtime.portal_ui")
    view = portal_module("components.members")
    active = dict(
        person("u-active", "suzuki", "new@example.test"), role="consumer", project="stock", deleted=False
    )
    removed = dict(
        person("retired", "yamada", "retired@example.test"),
        role="provider",
        project="stock",
        deleted=True,
    )
    ui.ctx.update(
        me=member(admin=True),
        members={"items": [active, removed], "next": "more", "projects": ["stock"]},
    )
    dom = render(view.members_view)[1]
    first = row_with(dom, "new@example.test")
    removed_row = row_with(dom, "retired@example.test")
    assert not any("削除" in content(b) for b in first.getElementsByTagName("button"))
    assert any(
        a.getAttribute("href") == "#/members/manage/u-active" for a in first.getElementsByTagName("a")
    )
    assert "suzuki" in content(first) and "利用者" not in content(first)
    assert "yamada" in content(removed_row) and "提供者" not in content(removed_row)


def test_later_notification_page_offers_previous_page(portal_module: Module) -> None:
    """既読通知の後続ページには前の通知に戻る操作と各通知の状態が表示される。"""
    ui = portal_module("runtime.portal_ui")
    notices = portal_module("components.notifications")
    entries = [
        {
            "id": f"n{i}",
            "project": "stock",
            "sender": "運用窓口",
            "at": "2026-04-07T03:08:09Z",
            "title": f"事前案内{i}",
            "body": "点検予定",
            "unread": False,
        }
        for i in range(20)
    ]
    ui.ctx.update(me=member(), notice_offset=20, targets=[], notices={"unread": 0, "items": entries})
    dom = render(notices.notices_view)[1]
    assert "既読" in content(row_with(dom, "事前案内19"))
    assert any("新しい通知" in content(b) for b in dom.getElementsByTagName("button"))


def test_audit_history_paginates_filtered_records(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """業務監査の次ページではリクエストIDと操作の条件を保ち、対象の記録を表示する。"""
    actions = portal_module("actions.audit")
    page = portal_module("pages.organization.operation_history")
    api = portal_module("apis.activity")
    views = portal_module("components.audit")
    ui = portal_module("runtime.portal_ui")
    record = {
        "action": "approve",
        "at": "2026-04-07T03:08:09Z",
        "actor": "owner",
        "project": "stock",
        "owner": "supply",
        "asset_id": "inv",
        "environment": "sandbox",
        "detail": "承認済み",
        "request_id": "trace-review",
    }
    ui.ctx.update(
        me=dict(member(), auditor=True), audit_offset=0, audit_id="trace-review", audit_action="approve"
    )
    request = AsyncMock(return_value=[record])
    monkeypatch.setattr(api, "audit", request)
    monkeypatch.setattr(actions, "load", lambda: page.load_audit("operation-history"))
    asyncio.run(actions.audit_page(20))
    assert request.await_args is not None
    params = request.await_args.args[0]
    assert (
        params["request_id"] == "trace-review"
        and params["action"] == "approve"
        and int(params["offset"]) == 20
    )
    dom = render(views.audit_view)[1]
    assert "承認済み" in content(row_with(dom, "trace-review"))
    assert any("新しい記録" in content(b) for b in dom.getElementsByTagName("button"))


@pytest.mark.parametrize(
    "threshold",
    [
        pytest.param("", id="empty", marks=pytest.mark.case_detail("空欄のまま保存する。")),
        pytest.param("十", id="not-integer", marks=pytest.mark.case_detail("整数でない値で保存する。")),
        pytest.param("0", id="below-limit", marks=pytest.mark.case_detail("下限を下回る値で保存する。")),
        pytest.param(
            "100000001", id="above-limit", marks=pytest.mark.case_detail("上限を超える値で保存する。")
        ),
    ],
)
def test_invalid_alert_threshold_does_not_call_api(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, threshold: str
) -> None:
    """不正なしきい値を項目名と理由を持つエラーにし、設定の書き込みを行わない。"""
    actions = portal_module("actions.alerts")
    activity = portal_module("apis.activity")
    client = portal_module("apis.client")
    values = {"alert-target": "inventory/stock/sandbox", "alert-threshold": threshold}
    monkeypatch.setattr(actions, "value", values.__getitem__)
    submit = AsyncMock()
    monkeypatch.setattr(activity, "save_alert", submit)
    with pytest.raises(client.FieldError) as caught:
        asyncio.run(actions.save_alert())
    assert caught.value.fields == {
        "alert-threshold": "しきい値は1から100000000までの整数で入力してください。"
    }
    submit.assert_not_awaited()


def test_quota_observation_is_exact_to_managed_row(portal_module: Module) -> None:
    """未記録と明示的な通知・応答・拒否を分け、別の商品に誤って表示しない。"""
    ui = portal_module("runtime.portal_ui")
    alerts = portal_module("components.alerts")
    base = dict(target(), minutes=5, threshold=10, calls=10, stop=True, enabled=True)
    ui.ctx.update(
        me={"owners": ["supply"], "admin": False},
        targets=[dict(target(), id="/".join((base["asset_id"], base["project"], base["environment"])))],
    )

    def report(observation: dict[str, int | bool | None] | None, *, exact: bool = True) -> str:
        item = {**base, "observation": observation}
        if not exact:
            item["asset_id"] = "other-asset"
        ui.ctx["rules"] = [item]
        return content(render(alerts.alerts_view)[1])

    absent = report(None)
    assert "実行の観測：未記録" in absent and "HTTP 429 を確認" not in absent
    observed: dict[str, int | bool | None] = {
        "threshold_notice_recorded": True,
        "threshold_response_status": None,
        "project_period_rejection_observed": False,
    }
    assert "到達時の実応答：未記録" in report(observed)
    combined = report(
        {**observed, "threshold_response_status": 200, "project_period_rejection_observed": True}
    )
    assert "到達時の呼び出しの実応答：HTTP 200" in combined
    assert "プロジェクト別期間上限による HTTP 429 を確認しました" in combined
    assert "HTTP 200" not in report({**observed, "threshold_response_status": 200}, exact=False)
    idle = report({**observed, "threshold_notice_recorded": False})
    assert "上限到達通知を記録しました" not in idle
