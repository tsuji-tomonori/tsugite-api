"""実行監査が当時の公開仕様と利用承認を記録し、現在の状態で書き換えないことを確かめる。"""

from copy import deepcopy

from app.apis.consumer import gateway
from app.core.spec_yaml import dump_spec, load_spec
from fastapi import Response
from sqlalchemy.orm import Session
from tsugite_db.models import Access, AccessLog, Asset, Event
from tsugite_db.session import engine

from tests.support.catalog import FORM, headers, invocation_headers, publish_asset

DETAIL = "/api/access-logs/detail"
PROOF_FIELDS = ("spec_release_number", "approval_basis", "approval_request_id", "spec_api_version")


def apply_for_right(portal, url, user):
    return (
        portal.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "棚卸し"},
        )
        .raise_for_status()
        .json()
    )


def approve_right(portal, grant, owner):
    return (
        portal.post(
            "/api/requests/" + grant["id"],
            headers=owner,
            json={"action": "approve", "revision": grant["revision"], "reason": "合成の申請を確認"},
        )
        .raise_for_status()
        .headers["x-request-id"]
    )


def proof(portal, trace, viewer):
    result = portal.get(DETAIL, headers=viewer, params={"scope": "audit", "request_id": trace})
    return tuple(result.raise_for_status().json().get(key) for key in PROOF_FIELDS)


def test_invocation_audit_uses_the_executed_release_and_final_approval(portal, monkeypatch):
    """正常と上流失敗を当時の版・実際の承認に結び、再公開後の版や承認を過去へ移さない。"""
    owner, user, auditor = (headers(portal, role) for role in ("provider", "consumer", "auditor"))
    key = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    url = "/api/apis/" + key
    publish_asset(portal, url, owner).raise_for_status()
    first = approve_right(portal, apply_for_right(portal, url, user), owner)
    call = invocation_headers(portal, user)
    path = "/api/invoke/stock-lookup/sandbox/finance/items"
    original = portal.get(path, headers=call).raise_for_status().headers["x-request-id"]
    assert proof(portal, original, auditor) == (1, "manual", first, "1.0"), "[audit-recorded-provenance]"

    new = deepcopy(FORM)
    new["spec"]["info"]["version"] = "2.0"
    revision = portal.get(url, headers=owner).raise_for_status().json()["revision"]
    portal.put(url, params={"revision": revision}, headers=owner, json=new).raise_for_status()
    denied = portal.get(path, headers=call)
    assert denied.status_code == 403
    assert proof(portal, denied.headers["x-request-id"], auditor) == (None, None, None, None)
    publish_asset(portal, url, owner).raise_for_status()
    second = approve_right(portal, apply_for_right(portal, url, user), owner)
    assert first != second

    def unavailable(*_args):
        raise RuntimeError("合成の上流エラー")

    monkeypatch.setattr(gateway, "dispatch", unavailable)
    failed = portal.get(path, headers=call)
    assert failed.status_code == 502
    assert proof(portal, failed.headers["x-request-id"], auditor) == (2, "manual", second, "2.0")
    assert proof(portal, original, auditor) == (1, "manual", first, "1.0")
    personal = portal.get(DETAIL, headers=user, params={"request_id": original}).raise_for_status()
    assert set(PROOF_FIELDS).isdisjoint(personal.json())
    download = portal.get(
        "/api/access-logs/download",
        headers=auditor,
        params={"scope": "audit", "request_id": original},
    ).raise_for_status()
    assert first not in download.text
    assert all(name not in download.text for name in PROOF_FIELDS)


def test_invocation_audit_distinguishes_automatic_unknown_and_missing_release(portal):
    """自動承認を明示し、旧行・旧アプリによる更新・未一致仕様を推測で補わない。"""
    owner, user, auditor = (headers(portal, role) for role in ("provider", "consumer", "auditor"))
    form = {**FORM, "offers": {"sandbox": {"route": "auto"}}}
    key = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()["id"]
    url = "/api/apis/" + key
    publish_asset(portal, url, owner).raise_for_status()
    right = apply_for_right(portal, url, user)
    assert right["status"] == "approved"
    call = invocation_headers(portal, user)
    path = "/api/invoke/stock-lookup/sandbox/finance/items"
    trace = portal.get(path, headers=call).raise_for_status().headers["x-request-id"]
    assert proof(portal, trace, auditor) == (1, "automatic", None, "1.0")
    with Session(engine()) as db, db.begin():
        grant = db.get(Access, right["id"])
        assert grant is not None
        grant.decision_note = "承認根拠の記録機能のない旧版で更新"
        db.add(
            AccessLog(
                request_id="old-synthetic-call",
                actor="consumer",
                owner="supply",
                asset_id=key,
                project="finance",
                environment="sandbox",
                method="GET",
                operation="/items",
                status=200,
                duration_ms=20,
            )
        )
    later = portal.get(path, headers=call).raise_for_status().headers["x-request-id"]
    assert proof(portal, later, auditor) == (1, None, None, "1.0")
    assert proof(portal, trace, auditor) == (1, "automatic", None, "1.0")
    assert proof(portal, "old-synthetic-call", auditor) == (None, None, None, None)
    with Session(engine()) as db, db.begin():
        actual = db.get(Asset, key)
        assert actual is not None
        spec = load_spec(actual.spec)
        spec["info"]["version"] = "pending-origin-compatibility"
        actual.spec = dump_spec(spec)
    unrecorded = portal.get(path, headers=call).raise_for_status().headers["x-request-id"]
    assert proof(portal, unrecorded, auditor) == (None, None, None, None)
    assert proof(portal, trace, auditor) == (1, "automatic", None, "1.0")


def test_audit_detail_only_links_an_approval_within_current_business_scope(portal):
    """呼び出しを閲覧できる担当者でも、現在の業務監査範囲外の承認IDは開示しない。"""
    admin, lead, auditor = (headers(portal, role) for role in ("admin", "consumer", "auditor"))
    portal.put(
        "/api/workspace/units/receiving",
        headers=admin,
        json={"kind": "project", "name": "入荷"},
    ).raise_for_status()
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "consumer", "unit_id": "receiving", "leader": True},
    ).raise_for_status()
    with Session(engine()) as db, db.begin():
        db.add(
            Event(
                actor="synthetic-provider",
                owner="isolated-providers",
                asset_id="synthetic-inventory",
                project="another-unit",
                environment="sandbox",
                action="approve",
                detail="他の組織の合成承認理由",
                request_id="external-approval-id",
            )
        )
        db.add(
            AccessLog(
                request_id="visible-synthetic-call",
                actor="synthetic-requester",
                owner="isolated-providers",
                project="receiving",
                asset_id="synthetic-inventory",
                environment="sandbox",
                method="GET",
                operation="/items",
                status=200,
                duration_ms=20,
                spec_release_number=1,
                approval_basis="manual",
                approval_request_id="external-approval-id",
            )
        )
    assert proof(portal, "visible-synthetic-call", lead) == (1, "manual", None, None)
    assert proof(portal, "visible-synthetic-call", auditor) == (
        1,
        "manual",
        "external-approval-id",
        None,
    )
    assert (
        portal.get("/api/audit", params={"request_id": "external-approval-id"}, headers=lead)
        .raise_for_status()
        .json()
        == []
    )


def test_all_invocation_methods_record_the_selected_personal_approval(portal, monkeypatch):
    """プロジェクト共通の利用権がないとき、各HTTPメソッドは実際に適用した個人承認を記録する。"""
    owner, user, auditor = (headers(portal, role) for role in ("provider", "consumer", "auditor"))
    methods = ("DELETE", "GET", "PATCH", "POST", "PUT")
    form = deepcopy(FORM)
    spec = form["spec"]["paths"]["/items"]
    spec.update({method.lower(): deepcopy(spec["get"]) for method in methods if method != "GET"})
    key = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()["id"]
    url = "/api/apis/" + key
    publish_asset(portal, url, owner).raise_for_status()
    grant = (
        portal.post(
            url + "/requests",
            headers=user,
            json={
                "project": "finance",
                "environment": "sandbox",
                "reason": "個人の棚卸し",
                "personal": True,
            },
        )
        .raise_for_status()
        .json()
    )
    assert grant["id"].startswith(f"{key}/finance/sandbox/")
    decision = approve_right(portal, grant, owner)
    seen = []

    def response(_binding, method, *_arguments):
        seen.append(method)
        return Response(status_code=204)

    monkeypatch.setattr(gateway, "dispatch", response)
    call = invocation_headers(portal, user)
    for method in methods:
        result = portal.request(method, "/api/invoke/stock-lookup/sandbox/finance/items", headers=call)
        assert result.status_code == 204
        assert proof(portal, result.headers["x-request-id"], auditor) == (1, "manual", decision, "1.0")
    assert tuple(seen) == methods
