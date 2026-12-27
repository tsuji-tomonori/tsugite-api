"""操作前の状態と宛先から許される変更範囲を求め、実行後の行と照合する。"""

import json
from collections import Counter

import pytest

from tests.support.obligation_trace import row_changes
from tests.support.table_invariants import check_rows, check_transfer

TRANSFER = "POST /api/workspace/units/{key}/transfer"
REMOVE = "DELETE /api/workspace/units/{key}"
ADMIN = "PUT /api/members/{subject}/admin-role"
DELETE_MEMBER = "DELETE /api/members/{subject}"
APPLY = "POST /api/apis/{key}/requests"
ASSIGN = "PUT /api/task-assignment"
INVOCATION = "/api/invoke/"
AUTHORIZER = "api_auth.authorizer.authorize_event"
SYNC = "sync_member_emails.sync"
INSTALL = "app.migrate.install_catalog_sample"
INITIAL_ADMINISTRATORS = pytest.StashKey[set[str]]()

# 更新前の候補から絞る。列の追加は自動的に許可しない。
FIELDS = {
    "portal_members": "deleted",
    "directory_tree": "units revision",
    "portal_member_profiles": "full_name display_name revision",
    "api_keys": "digest revision",
    "access_rights": "status stage decision_note submission revision approval_basis approval_revision approval_request_id",
    "inquiries": "answer answered_at awaiting_confirmation revision",
    "provider_inquiries": "answer answered_at revision",
    "affiliations": "active leader title",
    "credential_rules": "ops revision",
    "scoped_operation_rules": "ops revision",
    "credential_leases": "generation issued expires nonce refresh_at revision",
    "upstream_limits": "rate burst scheduled_us",
    "alert_rules": "threshold minutes stop enabled calls window observation_generation trigger_request_id trigger_window",
}
ASSET_FIELDS = {
    "POST /api/apis": "version_root",
    "PUT /api/apis/{key}": "name summary tags auto_classified spec base_path release_note responsible offers published targets publication_request",
    "PUT /api/apis/{key}/policy": "policy",
    "PUT /api/apis/{key}/publication": "published publication_request",
    "PUT /api/apis/{key}/suspension": "suspended",
    "PUT /api/apis/{key}/version-retirement/{environment}": "retirements",
    "POST /api/apis/{key}/publication-decisions": "published publication_request auto_classified tags",
    "DELETE /api/apis/{key}": "removed_at published",
    TRANSFER: "owner offers policy publication_request",
    ASSIGN: "publication_request",
}


def allowed_fields(route, table):
    if table == "assets":
        return ASSET_FIELDS[route] + " revision" if route in ASSET_FIELDS else ""
    if table == "access_rights":
        if route == APPLY:
            return FIELDS[table] + " reason applicant subject"
        if route == ASSIGN:
            return "submission revision"
        if route == TRANSFER:
            return "submission stage revision"
        if not route.startswith("POST /api/requests"):
            return "status revision decision_note stage submission"
    if table == "portal_member_profiles":
        if route == DELETE_MEMBER:
            return FIELDS[table] + " email email_synced_at"
        if route == SYNC:
            return "email email_synced_at revision"
    if table == "api_keys":
        if route == TRANSFER:
            return "project revision"
        if route.startswith("DELETE"):
            return "revoked revision"
    if table == "credential_rules" and "/credential-limits/" in route:
        return "limit_minutes revision"
    if table == "provider_inquiries" and (
        route.endswith("/assignment") or route in (TRANSFER, "DELETE /api/apis/{key}")
    ):
        return "assignee revision"
    if route.endswith("/confirmation"):
        return (
            "confirmed revision" if table == "provider_inquiries" else "awaiting_confirmation revision"
        )
    if table == "affiliations" and route.startswith("DELETE"):
        return "active"
    if INVOCATION in route:
        if table == "upstream_limits":
            return "scheduled_us"
        if table == "alert_rules":
            return "calls window trigger_request_id trigger_window"
    return FIELDS.get(table, "")


def roster(rows, external):
    """未保存とJSONのnullは外部名簿に従い、保存済みなら指定された有効な本人だけを数える。"""
    record = rows["directory_tree"].get(("admin_roles",))
    stored = json.loads(record["units"]) if record else None
    if stored is not None:
        if (
            not isinstance(stored, list)
            or any(not isinstance(s, str) or not s for s in stored)
            or sorted(set(stored)) != stored
        ):
            raise ValueError("directory_tree.admin_roles.units: 名簿の形式または重複")
    deleted = {s for (s,), m in rows["portal_members"].items() if m["deleted"]}
    return set(stored if stored is not None else external) - deleted


def verify_admin(route, before, after, subject, grant, audits, external):
    """所属は別の操作でしか変更できない。最後の名簿を空にする削除も禁止する。"""
    original = roster(before, external)
    want = original | {subject} if grant else original - {subject}
    got = roster(after, external)
    if not got or got != want:
        raise ValueError("REQ-066/AC-01 directory_tree.admin_roles.units: 有効管理者の不一致")
    if before["affiliations"] != after["affiliations"]:
        raise ValueError("REQ-066/AC-01 affiliations.subject: 所属の巻き添え変更")
    changed = (
        want != original
        if route == ADMIN
        else not before["portal_members"].get((subject,), {}).get("deleted")
    )
    if len(audits) != int(changed):
        raise ValueError("REQ-066/AC-01 audit_events: 監査件数")
    entry = ("admin_roles",)
    old = before["directory_tree"].get(entry)
    new = after["directory_tree"].get(entry)
    if not changed:
        if old != new:
            raise ValueError("directory_tree.admin_roles: 再試行時に版が変化")
        return
    action = ("admin.grant" if grant else "admin.revoke") if route == ADMIN else "member.delete"
    if audits[0]["action"] != action or audits[0]["target_subject"] != subject:
        raise ValueError("audit_events.target_subject: 名簿の対象と不一致")
    if not new or new["revision"] != (old["revision"] if old else 0) + 1:
        raise ValueError("directory_tree.admin_roles.revision: 版が進んでいません")
    persisted = (old and json.loads(old["units"]) is not None) or route == ADMIN
    if json.loads(new["units"]) != (sorted(want) if persisted else None):
        raise ValueError("directory_tree.admin_roles.units: 外部名簿からの引継ぎ")


def target(route, table, row, kind, params, body, before, audits):
    key = params.get("key")
    if table == "directory_tree":
        keys = {
            ADMIN: {"admin_roles"},
            DELETE_MEMBER: {"admin_roles"},
            "PUT /api/publication-policy": {"publication"},
            "PUT /api/workspace/metadata/{key}": {"metadata"},
            "PUT /api/workspace/product-tags": {"product-tags"},
            TRANSFER: {"tree", "retired", "publication"},
            REMOVE: {"tree", "retired"},
        }
        return row["id"] in keys.get(route, {"tree"})
    if table in ("portal_members", "portal_member_profiles"):
        if "subject" in params:
            return row["subject"] == params["subject"]
        if route == SYNC:
            return True
        return any(row["subject"] == a["target_subject"] for a in audits)
    if table == "affiliations":
        if route == TRANSFER:
            return row["unit_id"] == (key if kind == "D" else body["destination"])
        return (row["subject"], row["unit_id"]) == (
            body.get("subject", params.get("subject")),
            body.get("unit_id", params.get("unit_id")),
        )
    if table in ("inquiries", "provider_inquiries"):
        if route in (TRANSFER, "DELETE /api/apis/{key}"):
            return (
                before["assets"][(row["asset_id"],)]["owner"] == key
                if route == TRANSFER
                else row["asset_id"] == key
            )
        return row["id"] == (params.get("inquiry_id") or body.get("inquiry_id", "")).replace("-", "")
    if table == "api_keys":
        if route == TRANSFER:
            return before[table][row["id"],]["project"] == key and row["project"] == body["destination"]
        return (
            row["project"] == body.get("project")
            if kind == "C"
            else row["id"] == (key or params["key_id"])
        )
    if table == "assets":
        if route == "POST /api/apis":
            return row["owner"] == body["owner"] if kind == "C" else row["id"] == body["version_of"]
        if route == ASSIGN:
            return row["id"] == body["key"]
        if route == TRANSFER:
            old = before[table][row["id"],]
            return old["owner"] == key or any(
                key in (old[field] or "") for field in ("policy", "offers", "publication_request")
            )
        return row["id"] == key or route == INSTALL
    if table == "access_rights":
        if route == TRANSFER:
            if kind == "U":
                return key in (before[table][row["id"],]["submission"] or "")
            return row["project"] == (key if kind == "D" else body["destination"])
        if route == ASSIGN:
            return row["id"] == body["key"]
        if row["asset_id"] != key:
            return False
        if route == APPLY:
            return (
                row["environment"] == body["environment"]
                and row["project"] == body["project"]
                and bool(row["subject"]) == body.get("personal", False)
            )
        if "environment" in params:
            if row["environment"] != params["environment"] or row["project"] != params["project"]:
                return False
            identity = f"{key}/{params['project']}/{params['environment']}"
            if "principal" in params:
                identity += "/" + params["principal"]
            return row["id"] == identity
        return True
    if table == "scoped_operation_rules":
        if route in (TRANSFER, REMOVE):
            return row["project"] == (key if kind == "D" else body["destination"])
        return (row["asset_id"], row["environment"], row["project"], row["subject"]) == (
            key,
            body["environment"],
            body["project"],
            body["subject"],
        )
    if table == "credential_rules":
        if "/operation-policy" in route:
            return row["id"] in {
                prefix + key + "/" + body["subject"] for prefix in ("person/", "person-shadow/")
            }
        if route in (TRANSFER, REMOVE):
            if row["id"].startswith("unit/"):
                return row["id"] == "unit/" + (key if kind == "D" else body["destination"])
            return any(
                old["project"] == key
                and row["id"].endswith("/" + old["asset_id"] + "/" + old["subject"])
                for old in before["scoped_operation_rules"].values()
            )
        return row["id"] == ("unit/" if params["kind"] == "units" else "api/") + key
    if table in ("alert_rules", "upstream_limits"):
        if route == TRANSFER:
            return row["project"] == (key if kind == "D" else body["destination"])
        if INVOCATION in route:
            asset = next((a for (a,), r in before["asset_routes"].items() if r["slug"] == key), key)
            return (
                row["asset_id"] == asset
                and row["environment"] == params["environment"]
                and (table != "alert_rules" or row["project"] == params["project"])
            )
        if table == "alert_rules":
            return all(row[field] == body[field] for field in ("project", "asset_id", "environment"))
        return row["asset_id"] == key and row["environment"] == params["environment"]
    if table == "stop_reasons":
        return row["target"] == key
    if table == "notice_reads":
        return row["notice_id"] == key
    if table == "spec_releases" or (table == "asset_routes" and key):
        return route == INSTALL or row["asset_id"] == key
    return True


def verify(record, before, after, http, params, external):
    if not record["changes"]:
        return
    route = record["route"]
    status = record["status"]
    body = {}
    if http and "application/json" in http.headers.get("content-type", "") and http.content:
        body = json.loads(http.content)
    if route == "DELETE /api/workspace/memberships":
        params.update(http.url.params)
    audits = [r for k, r in after["audit_events"].items() if k not in before["audit_events"]]
    action_counts = Counter(
        (
            a["request_id"],
            a["action"],
            a["target_subject"],
            a["asset_id"],
            a["project"],
            a["environment"],
        )
        for a in audits
    )
    if any(n > 1 for n in action_counts.values()):
        raise ValueError(f"{route} audit_events: 同一対象の監査が重複しています")
    if route in (ADMIN, DELETE_MEMBER) and 200 <= status < 300:
        verify_admin(route, before, after, params["subject"], body.get("admin", False), audits, external)
    if route == TRANSFER and 200 <= status < 300:
        check_transfer(before, after, params["key"], body["destination"])
    checked = Counter()
    for table, key, old, new, columns in row_changes(before, after):
        if table == "access_rights" and record["competing"] and INVOCATION in route:
            continue
        kind = "C" if not old else "D" if not new else "U"
        row = new or old
        checked[table, kind] += 1
        ordinal = sorted(before[table].keys() | after[table].keys()).index(key) + 1
        label = f"{route} {status} {table} 行{ordinal} {kind} {','.join(columns)}"
        if kind == "U":
            extra = set(columns) - set(allowed_fields(route, table).split())
            if extra:
                raise ValueError(f"{label}: 更新対象外の列 {sorted(extra)}")
            if "revision" in old and new["revision"] <= old["revision"]:
                raise ValueError(f"{label}: 更新版が進んでいません")
        if not target(route, table, row, kind, params, body, before, audits):
            raise ValueError(f"{label}: 操作の対象外です")
        if (
            route not in (TRANSFER, REMOVE)
            and table
            not in (
                "audit_events",
                "invocation_units",
                "notices",
                "access_rights",
                "provider_inquiries",
                "credential_rules",
            )
            and checked[table, kind] > len(record.get("statuses", [status]))
        ):
            raise ValueError(f"{label}: 更新件数が過剰です")
    check_rows(before, after, len(record.get("statuses", [status])))
