"""管理者が追加・削除し、同一メールで再登録しても旧利用権を復活させない。"""

import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

from app.core.auth import DEMO_GROUPS

from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset


def test_member_lifecycle(portal):
    """管理者が追加・削除し、同一メールで再登録しても旧利用権を復活させない"""
    admin, other = (headers(portal, r) for r in ("admin", "auditor"))
    data = {
        "full_name": "試験 花子",
        "email": "account@example.org",
        "role": "consumer",
        "project": "finance",
    }
    assert portal.post("/api/members", headers=other, json=data).status_code == 403
    member = portal.post("/api/members", headers=admin, json=data).raise_for_status().json()
    assert portal.post("/api/members", headers=admin, json=data).status_code == 409
    assert any(
        m["subject"] == member["subject"]
        for m in portal.get("/api/members", headers=admin).json()["items"]
    )
    user = headers(portal, data["email"])
    assert portal.get("/api/me", headers=user).json()["projects"] == ["finance"]
    assert portal.delete("/api/members/admin?username=admin", headers=admin).status_code == 409
    portal.delete(
        "/api/members/" + member["subject"], params={"username": data["email"]}, headers=admin
    ).raise_for_status()
    assert (
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": member["subject"], "unit_id": "finance"},
        ).status_code
        == 409
    )
    assert (
        portal.delete(
            "/api/workspace/memberships",
            headers=admin,
            params={"subject": member["subject"], "unit_id": "absent"},
        ).status_code
        == 404
    )
    assert (
        portal.delete("/api/members/absent", headers=admin, params={"username": "absent"}).status_code
        == 404
    )
    assert portal.get("/api/dashboard", headers=user).status_code == 403
    assert portal.post("/api/demo/" + data["email"]).status_code == 404
    second = portal.post("/api/members", headers=admin, json=data).json()
    assert second["subject"] != member["subject"]
    assert portal.get("/api/me", headers=user).status_code == 403


def test_listing_revisions(portal):
    """掲載内容の修正と仕様の変更を区別し、競合を検知し、削除後も監査を保持する"""
    owner, user = (headers(portal, r) for r in ("provider", "consumer"))
    key, url, path = approved(portal, owner, user)
    call = invocation_headers(portal, user)
    revision = portal.get(url, headers=owner).json()["revision"]
    change = {**FORM, "name": "在庫照会v2"}
    assert portal.put(url, params={"revision": revision}, headers=user, json=change).status_code == 403
    updated = (
        portal.put(url, params={"revision": revision}, headers=owner, json=change)
        .raise_for_status()
        .json()
    )
    assert updated["published"] and portal.get(path, headers=call).is_success
    assert portal.put(url, params={"revision": revision}, headers=owner, json=FORM).status_code == 409
    change = deepcopy(change)
    change["spec"]["info"]["version"] = "2.0"
    updated = (
        portal.put(url, params={"revision": updated["revision"]}, headers=owner, json=change)
        .raise_for_status()
        .json()
    )
    assert not updated["published"] and portal.get(path, headers=call).status_code == 403
    publish_asset(portal, url, owner).raise_for_status()
    right = portal.post(
        url + "/requests",
        headers=user,
        json={"project": "finance", "environment": "sandbox", "reason": "新版の利用"},
    ).json()
    assert right["status"] == "pending"
    revision = portal.get(url, headers=owner).json()["revision"]
    portal.delete(url, params={"revision": revision}, headers=owner).raise_for_status()
    assert (
        portal.get(url, headers=owner).status_code == 404
        and portal.get(path, headers=call).status_code == 404
    )
    assert {"edit", "delete", "reject", "revoke"} <= {
        r["action"] for r in portal.get("/api/audit", headers=owner, params={"asset_id": key}).json()
    }
    assert len(portal.get("/api/access-logs?status=200", headers=user).json()) == 1


def test_notification_scope(portal, monkeypatch):
    """管理者・提供者の通知先を制御し、同じプロジェクトでも既読状態を利用者ごとに保持する"""
    monkeypatch.setitem(DEMO_GROUPS, "second", ["use-finance"])
    monkeypatch.setitem(DEMO_GROUPS, "other", ["use-another"])
    owner, user, second, other, admin = (
        headers(portal, r) for r in ("provider", "consumer", "second", "other", "admin")
    )
    key, _, _ = approved(portal, owner, user)
    for project, data in (
        ("sales", {"name": "営業部", "kind": "department"}),
        ("finance", {"name": "受注から出荷までの納期改善", "kind": "project", "parent": "sales"}),
    ):
        portal.put(f"/api/workspace/units/{project}", headers=admin, json=data).raise_for_status()
    label = "営業部 / 受注から出荷までの納期改善"
    labels = portal.get("/api/me", headers=admin).raise_for_status().json()["known_project_labels"]
    assert labels == {"finance": label, "supply": "名称未登録（supply）"}
    assert portal.get("/api/me", headers=owner).json()["known_project_labels"] == {}
    targets = portal.get("/api/management-targets", headers=owner).raise_for_status().json()
    assert [(target["project"], target["project_label"]) for target in targets] == [("finance", label)]
    assert portal.get("/api/management-targets", headers=user).json() == []
    msg = {
        "project": "finance",
        "asset_id": key,
        "title": "メンテナンス",
        "body": "翌日10時に更新します",
    }
    assert portal.post("/api/notifications", headers=user, json=msg).status_code == 403
    assert (
        portal.post("/api/notifications", headers=owner, json={**msg, "project": "*"}).status_code == 403
    )
    notice = portal.post("/api/notifications", headers=owner, json=msg).raise_for_status().json()["id"]
    assert portal.put("/api/notifications/" + notice + "/read", headers=other).status_code == 404
    portal.put("/api/notifications/" + notice + "/read", headers=user).raise_for_status()
    portal.post(
        "/api/notifications", headers=admin, json={**msg, "project": "*", "asset_id": ""}
    ).raise_for_status()
    for actor, count in ((user, 1), (second, 2), (other, 1)):
        assert portal.get("/api/notifications/count", headers=actor).json()["unread"] == count


def test_alert_window_and_access_logs(portal, monkeypatch, request):
    """同時実行の上限、通知のみ・停止・解除、次期間の回復、メトリクス集計とログの閲覧範囲を確認する"""
    from app.apis.organization import alerts

    monkeypatch.setattr(alerts, "time", lambda: 600.0)
    monkeypatch.setitem(DEMO_GROUPS, "other", ["use-another"])
    owner, user, other, admin = (headers(portal, r) for r in ("provider", "consumer", "other", "admin"))
    key, _, path = approved(portal, owner, user)
    call = invocation_headers(portal, user)
    rule = {
        "asset_id": key,
        "project": "finance",
        "environment": "sandbox",
        "threshold": 2,
        "minutes": 1,
        "stop": True,
    }
    assert portal.put("/api/alerts", headers=user, json=rule).status_code == 403
    portal.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(lambda _: portal.get(path, headers=call).status_code, range(4)))
    assert sorted(codes) == [200, 200, 429, 429]
    assert len(portal.get("/api/audit?action=invoke.start", headers=user).json()) == 2
    assert portal.get("/api/notifications/count", headers=user).json()["unread"] == 1
    rows = [
        json.loads(line)
        for line in portal.get("/api/access-logs/download", headers=user).text.splitlines()
    ]
    for actor in (admin, user, owner):
        assert portal.get("/api/dashboard", headers=actor).json()["calls"] == 4
        pts = portal.get("/api/metrics?minutes=5&project=finance", headers=actor).json()["points"]
        assert sum(p["success"] for p in pts) == 2 and sum(p["denied"] for p in pts) == 2
    assert portal.get("/api/access-logs/download", headers=other).text == ""
    assert sum(p["calls"] for p in portal.get("/api/metrics", headers=other).json()["points"]) == 0
    denied = next(r for r in rows if r["status"] == 429)
    assert denied["reason"] == "http_429" and "limit_kind" not in denied
    detail_path = "/api/access-logs/detail"
    params = {"request_id": denied["request_id"]}
    detail = portal.get(detail_path, params=params, headers=user).raise_for_status().json()
    assert detail["started_at"] <= detail["responded_at"]
    assert detail["error_code"] == "project_period_limit"
    assert detail["request_id"] == denied["request_id"]
    assert "operator_action" not in detail
    assert portal.get(detail_path, params=params, headers=other).status_code == 404
    assert portal.get(detail_path, params={"request_id": "missing"}, headers=user).status_code == 404
    assert len(portal.get("/api/access-logs?limit=2", headers=user).json()) == 2
    events = portal.get("/api/audit", params={"request_id": denied["request_id"]}, headers=admin).json()
    assert [r["action"] for r in events] == ["invoke.denied"]
    request.node.user_properties.extend(
        [
            (
                "trace_sample",
                json.dumps(
                    {"業務監査": events, "HTTPアクセスログ": denied}, ensure_ascii=False, indent=2
                ),
            ),
            ("access_sample", json.dumps(rows, ensure_ascii=False)),
            (
                "finding",
                "同時呼び出し4件のうち2件を転送し、2件は429で停止。リクエストIDで業務監査と照合し、別プロジェクトのダウンロードが0件であることを確認。",
            ),
        ]
    )
    monkeypatch.setattr(alerts, "time", lambda: 660.0)
    resumed = portal.get(path, headers=call)
    assert resumed.status_code == 200
    resumed_key = resumed.headers["X-Request-ID"]
    history = portal.get(detail_path, params={"request_id": resumed_key}, headers=user).json()
    assert (history["request_id"], history["status"], history["error_code"]) == (resumed_key, 200, None)
    portal.put(
        "/api/alerts", headers=admin, json={**rule, "stop": False, "threshold": 1}
    ).raise_for_status()
    assert [portal.get(path, headers=call).status_code for _ in range(2)] == [200, 200]
    assert portal.get("/api/notifications/count", headers=user).json()["unread"] == 2
    portal.put("/api/alerts", headers=admin, json={**rule, "enabled": False}).raise_for_status()
    assert portal.get(path, headers=call).status_code == 200


def test_alert_windows_share_server_observation(portal, monkeypatch):
    """長さが異なる2件を1つのサーバー時点で読み、UTC境界の直前と直後を区別する。"""
    from datetime import UTC, datetime
    from unittest.mock import Mock

    from app.apis.organization import alerts

    owner, user = (headers(portal, role) for role in ("provider", "consumer"))
    first, _, short = approved(portal, owner, user)
    second, _, long = approved(portal, owner, user, slug="second-window-stock")
    token = invocation_headers(portal, user)
    monkeypatch.setattr(alerts, "time", lambda: 599.75)
    for asset, path, minutes in ((first, short, 1), (second, long, 5)):
        portal.put(
            "/api/alerts",
            headers=owner,
            json={
                "asset_id": asset,
                "project": "finance",
                "environment": "sandbox",
                "threshold": 1,
                "minutes": minutes,
                "stop": True,
            },
        ).raise_for_status()
        assert portal.get(path, headers=token).status_code == 200

    def snapshot():
        rows = portal.get("/api/alerts", headers=owner).raise_for_status().json()
        return {
            row["asset_id"]: (row["calls"], datetime.fromisoformat(row["window_ends_at_utc"]))
            for row in rows
        }

    near_boundary = Mock(side_effect=[599.75, 600])
    monkeypatch.setattr(alerts, "time", near_boundary)
    assert snapshot() == {
        first: (1, datetime(1970, 1, 1, 0, 10, tzinfo=UTC)),
        second: (1, datetime(1970, 1, 1, 0, 10, tzinfo=UTC)),
    }, "[alert-single-utc-window]"
    assert near_boundary.call_count == 1
    monkeypatch.setattr(alerts, "time", lambda: 600)
    assert snapshot() == {
        first: (0, datetime(1970, 1, 1, 0, 11, tzinfo=UTC)),
        second: (0, datetime(1970, 1, 1, 0, 15, tzinfo=UTC)),
    }
    assert portal.get(short, headers=token).status_code == 200


def test_log_download_pages(portal):
    """同じ時刻の251件を複数ページに分けて全件取得し、重複・欠落と時差を確認する"""
    from datetime import UTC, datetime, timedelta, timezone

    from sqlalchemy import event
    from sqlalchemy.orm import Session
    from tsugite_db.models import AccessLog
    from tsugite_db.session import engine

    user = headers(portal, "consumer")
    stamp = datetime.now(UTC)
    with Session(engine()) as db:
        for n in range(251):
            db.add(
                AccessLog(
                    request_id=f"req{n:03}",
                    at=stamp,
                    actor="consumer",
                    owner="supply",
                    project="finance",
                    asset_id="example",
                    environment="sandbox",
                    method="GET",
                    operation="/stock",
                    status=200,
                    duration_ms=n,
                )
            )
        db.commit()
    legacy = (
        portal.get("/api/access-logs/detail?request_id=req000", headers=user).raise_for_status().json()
    )
    assert legacy["started_at"] is legacy["responded_at"] is legacy["error_code"] is None
    jst = timezone(timedelta(hours=9))
    params = {
        "start": (stamp - timedelta(seconds=1)).astimezone(jst).isoformat(),
        "end": (stamp + timedelta(seconds=1)).astimezone(jst).isoformat(),
    }
    reads = []
    database = engine()

    def observe(_connection, _cursor, statement, parameters, _context, _many):
        if "FROM invocation_logs" in statement:
            reads.append(parameters)

    event.listen(database, "before_cursor_execute", observe)
    try:
        for offset in (0, 20, 200, 240, 260):
            reads.clear()
            page = portal.get(
                "/api/access-logs",
                headers=user,
                params={**params, "numbered": True, "offset": offset, "limit": 21},
            ).raise_for_status()
            assert page.headers["x-total-count"] == "251"
            assert [row["request_id"] for row in page.json()] == [
                f"req{n:03}" for n in range(offset, min(251, offset + 21))
            ]
            assert len(reads) == (1 if offset >= 251 else 2)
            if offset == 240:
                assert reads[-1][-1] == 0
    finally:
        event.remove(database, "before_cursor_execute", observe)
    other = portal.get(
        "/api/access-logs", headers=headers(portal, "provider"), params={**params, "numbered": True}
    ).raise_for_status()
    assert other.headers["x-total-count"] == "0" and other.json() == []
    path = "/api/access-logs/download"
    first = portal.get(path, headers=user, params=params).raise_for_status()
    second = portal.get(
        path, headers=user, params={**params, "cursor": first.headers["x-next-cursor"]}
    ).raise_for_status()
    assert len(first.text.splitlines()) == 250 and len(second.text.splitlines()) == 1
    assert [json.loads(row)["request_id"] for row in (first.text + second.text).splitlines()] == [
        f"req{n:03}" for n in range(251)
    ]
    assert "x-next-cursor" not in second.headers


def test_admin_metrics_across_pages(portal):
    """管理者が同時刻の501件をカーソル非対応のDBで集計しても、失敗や二重計上が起きない。"""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import event
    from sqlalchemy.orm import Session
    from tsugite_db.models import AccessLog
    from tsugite_db.session import engine

    admin = headers(portal, "admin")
    stamp = datetime(2026, 1, 2, 0, 59, 59, 999999, UTC)
    start = stamp.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    database = engine()
    with Session(database) as db:
        db.add_all(
            AccessLog(
                request_id=f"req{n:03}",
                at=stamp,
                actor="consumer",
                owner="supply",
                project="finance",
                asset_id="example",
                environment="sandbox",
                method="GET",
                operation="/stock",
                status=403 if n == 500 else 200,
                duration_ms=n,
            )
            for n in range(501)
        )
        db.commit()

    history_sql = []

    def reject_server_cursor(conn, cursor, statement, parameters, context, executemany):
        if "FROM invocation_logs" in statement:
            history_sql.append(statement)
        assert not context.execution_options.get("stream_results")
        assert not context.execution_options.get("yield_per")

    event.listen(database, "before_cursor_execute", reject_server_cursor)
    try:
        params = {
            "minutes": "60",
            "start": start.isoformat(),
            "end": (start + timedelta(hours=3)).isoformat(),
        }
        data = portal.get("/api/metrics", params=params, headers=admin).raise_for_status().json()
    finally:
        event.remove(database, "before_cursor_execute", reject_server_cursor)
    assert len(history_sql) == 1 and "GROUP BY" in history_sql[0]
    assert [p["calls"] for p in data["points"]] == [0, 501, 0]
    active = [point for point in data["points"] if point["calls"]]
    assert len(active) == 1
    assert active[0] == {
        "at": stamp.replace(minute=0, second=0, microsecond=0).isoformat(),
        "calls": 501,
        "success": 500,
        "errors": 1,
        "denied": 1,
        "avg_ms": 250.0,
        "max_ms": 500,
    }


def test_inquiry_badge_independent_of_read_state(portal):
    """回答、本人確認、通知の既読を別々に操作し、本人の対応件数だけが変わる。"""
    from uuid import uuid4

    admin, user = (headers(portal, role) for role in ("admin", "consumer"))

    def counts(actor):
        return portal.get("/api/notifications/count", headers=actor).raise_for_status().json()

    assert counts(user) == {"unread": 0, "actionable": 0}
    key = uuid4().hex
    portal.post(
        "/api/inquiries", headers=user, json={"inquiry_id": key, "question": "利用条件を確認したい"}
    ).raise_for_status()
    assert counts(admin)["actionable"] == 1
    msg = {"title": "全員へ", "body": "配備しました", "project": "*", "asset_id": ""}
    ident = portal.post("/api/notifications", headers=admin, json=msg).raise_for_status().json()["id"]
    assert counts(admin) == {"unread": 1, "actionable": 1}
    portal.put("/api/notifications/" + ident + "/read", headers=admin).raise_for_status()
    assert counts(admin) == {"unread": 0, "actionable": 1}
    portal.put(
        "/api/inquiries/" + key + "/reply", headers=admin, json={"answer": "確認しました"}
    ).raise_for_status()
    assert counts(admin)["actionable"] == 0 and counts(user)["actionable"] == 1
    portal.put("/api/inquiries/" + key + "/confirmation", headers=user).raise_for_status()
    assert counts(user) == {"unread": 1, "actionable": 0}


def test_project_period_observation_follows_terminal_response_and_generation(portal, monkeypatch):
    """所有者の同じ世代・期間にだけ実際の通知、200、固有の429を結ぶ。"""
    from app.apis.organization import alerts
    from sqlalchemy import event
    from tsugite_db.session import engine

    database = engine()
    now = 600
    monkeypatch.setattr(alerts, "time", lambda: now)
    owner, user = (headers(portal, r) for r in ("provider", "consumer"))
    asset, _, path = approved(portal, owner, user)
    actor = invocation_headers(portal, user)
    rule = {
        "asset_id": asset,
        "project": "finance",
        "environment": "sandbox",
        "threshold": 1,
        "minutes": 1,
        "stop": True,
    }

    def read(auth):
        reads = []

        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            if "FROM alert_rules" in " ".join(statement.split()):
                reads.append(statement)

        event.listen(database, "before_cursor_execute", observe)
        try:
            result = portal.get("/api/alerts", headers=auth).raise_for_status().json()[0]
        finally:
            event.remove(database, "before_cursor_execute", observe)
        assert len(reads) == 1
        return result

    def observation():
        return read(owner)["observation"]

    portal.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    assert observation() == {
        "threshold_notice_recorded": False,
        "threshold_response_status": None,
        "project_period_rejection_observed": False,
    }
    assert read(user)["observation"] is None
    assert portal.get(path, headers=actor).status_code == 200
    assert observation() == {
        "threshold_notice_recorded": True,
        "threshold_response_status": 200,
        "project_period_rejection_observed": False,
    }
    assert portal.get(path, headers=actor).status_code == 429
    assert observation()["project_period_rejection_observed"]
    assert read(owner)["window_ends_at_utc"].startswith("1970-01-01T00:11:")
    portal.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    assert not observation()["project_period_rejection_observed"]
    assert observation()["threshold_response_status"] is None
    assert portal.get(path, headers=actor).status_code == 200
    now = 660
    assert not observation()["threshold_notice_recorded"]
    assert observation()["threshold_response_status"] is None
    assert not observation()["project_period_rejection_observed"]
