"""環境制限、共有利用権と更新対象を実行SQLで再確認する。"""

import json
import os
from pathlib import Path

from tests.formal.proofs.sql_input import select
from tests.formal.proofs.sql_replay import compare, isolated

inputs = select(json.loads(Path(os.environ["SQL_OPERATIONS"]).read_text()))[0]


def test_environment():
    """holders の合成入力で業務上の許容行、変換結果、確定結果の一致を確認する。"""
    data = json.loads('{"access_rights": [{"applicant": "alice", "approval_basis": "manual", "approval_request_id": "req-a/p/prod", "approval_revision": 3, "asset_id": "a", "decision_note": "same", "environment": "prod", "id": "a/p/prod", "project": "p", "reason": "trial", "revision": 3, "stage": null, "status": "approved", "subject": null, "submission": "{}"}], "directory_tree": [], "scoped_operation_rules": []}')
    fault = "environment" if os.getenv("SQL_INJECT") == "1" else None
    with isolated(os.getenv("SQL_DATABASE", "sqlite://")) as (conn, _):
        result = compare(conn, inputs["holders"], "holders", 0, data, fault)
    assert result["expected"] == result["model"] == result["observed"], "[sql-environment]"


def test_duplicates():
    """rules の合成入力で業務上の許容行、変換結果、確定結果の一致を確認する。"""
    data = json.loads('{"access_rights": [{"applicant": "alice", "approval_basis": "manual", "approval_request_id": "req-a/p/dev", "approval_revision": 3, "asset_id": "a", "decision_note": "same", "environment": "dev", "id": "a/p/dev", "project": "p", "reason": "trial", "revision": 3, "stage": null, "status": "approved", "subject": null, "submission": "{}"}, {"applicant": "alice", "approval_basis": "manual", "approval_request_id": "req-a/p/prod", "approval_revision": 3, "asset_id": "a", "decision_note": "same", "environment": "prod", "id": "a/p/prod", "project": "p", "reason": "trial", "revision": 3, "stage": null, "status": "approved", "subject": null, "submission": "{}"}], "directory_tree": [], "scoped_operation_rules": [{"asset_id": "a", "environment": "prod", "ops": "[\\"read\\"]", "project": "p", "revision": 1, "subject": "alice"}]}')
    fault = "duplicates" if os.getenv("SQL_INJECT") == "1" else None
    with isolated(os.getenv("SQL_DATABASE", "sqlite://")) as (conn, _):
        result = compare(conn, inputs["rules"], "rules", 0, data, fault)
    assert result["expected"] == result["model"] == result["observed"], "[sql-duplicates]"


def test_null():
    """rules の合成入力で業務上の許容行、変換結果、確定結果の一致を確認する。"""
    data = json.loads('{"access_rights": [{"applicant": "alice", "approval_basis": "manual", "approval_request_id": "req-a/p/dev", "approval_revision": 3, "asset_id": "a", "decision_note": "same", "environment": "dev", "id": "a/p/dev", "project": "p", "reason": "trial", "revision": 3, "stage": null, "status": "approved", "subject": null, "submission": "{}"}, {"applicant": "alice", "approval_basis": "manual", "approval_request_id": "req-a/p/prod", "approval_revision": 3, "asset_id": "a", "decision_note": "same", "environment": "prod", "id": "a/p/prod", "project": "p", "reason": "trial", "revision": 3, "stage": null, "status": "approved", "subject": null, "submission": "{}"}], "directory_tree": [], "scoped_operation_rules": [{"asset_id": "a", "environment": "prod", "ops": "[\\"read\\"]", "project": "p", "revision": 1, "subject": "alice"}]}')
    fault = "null" if os.getenv("SQL_INJECT") == "1" else None
    with isolated(os.getenv("SQL_DATABASE", "sqlite://")) as (conn, _):
        result = compare(conn, inputs["rules"], "rules", 0, data, fault)
    assert result["expected"] == result["model"] == result["observed"], "[sql-null]"


def test_stale():
    """revoke の合成入力で業務上の許容行、変換結果、確定結果の一致を確認する。"""
    data = json.loads('{"access_rights": [{"applicant": "alice", "approval_basis": "manual", "approval_request_id": "req-a/p/dev", "approval_revision": 3, "asset_id": "a", "decision_note": "same", "environment": "dev", "id": "a/p/dev", "project": "p", "reason": "trial", "revision": 3, "stage": null, "status": "approved", "subject": null, "submission": "{}"}], "directory_tree": [], "scoped_operation_rules": []}')
    fault = "stale" if os.getenv("SQL_INJECT") == "1" else None
    with isolated(os.getenv("SQL_DATABASE", "sqlite://")) as (conn, _):
        result = compare(conn, inputs["revoke"], "revoke", 1, data, fault)
    assert result["expected"] == result["model"] == result["observed"], "[sql-stale]"


def test_stale_admin():
    """admins の合成入力で業務上の許容行、変換結果、確定結果の一致を確認する。"""
    data = json.loads('{"access_rights": [], "directory_tree": [{"id": "admin_roles", "revision": 3, "units": "[\\"alice\\",\\"bob\\"]"}], "scoped_operation_rules": []}')
    fault = "stale_admin" if os.getenv("SQL_INJECT") == "1" else None
    with isolated(os.getenv("SQL_DATABASE", "sqlite://")) as (conn, _):
        result = compare(conn, inputs["admins"], "admins", 1, data, fault)
    assert result["expected"] == result["model"] == result["observed"], "[sql-stale_admin]"


def test_translation():
    """holders の合成入力で業務上の許容行、変換結果、確定結果の一致を確認する。"""
    data = json.loads('{"access_rights": [{"applicant": "alice", "approval_basis": "manual", "approval_request_id": "req-a/p/prod", "approval_revision": 3, "asset_id": "a", "decision_note": "same", "environment": "prod", "id": "a/p/prod", "project": "p", "reason": "trial", "revision": 3, "stage": null, "status": "approved", "subject": null, "submission": "{}"}], "directory_tree": [], "scoped_operation_rules": []}')
    fault = "translation" if os.getenv("SQL_INJECT") == "1" else None
    with isolated(os.getenv("SQL_DATABASE", "sqlite://")) as (conn, _):
        result = compare(conn, inputs["holders"], "holders", 0, data, fault)
    assert result["expected"] == result["model"] == result["observed"], "[sql-translation]"
