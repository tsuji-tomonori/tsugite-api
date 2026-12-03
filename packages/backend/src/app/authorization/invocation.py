"""ゲートウェイと転送直前の双方で最新の利用権をCedarに照合する。"""

import json
from pathlib import Path

from cedarpy import PolicySet, Schema, is_authorized, validate_policies
from fastapi import HTTPException
from tsugite_db.models import Access, PortalKey

from app.core.auth import check_member
from app.core.catalog import right_id
from app.core.workspace import allowed_audience, private_project, stopped

SOURCE = Path(__file__).with_name("invocation.cedar").read_text()
SCHEMA = Schema.from_str(
    'entity Caller; entity Product; action "invoke" appliesTo { principal: Caller, resource: Product, '
    "context: { approved: Bool, member: Bool, personal: Bool, audience: Bool, stopped: Bool } };"
)
if not validate_policies(SOURCE, SCHEMA).validation_passed:
    raise ValueError("呼び出しポリシーがスキーマに適合しません")
POLICIES = PolicySet.from_str(SOURCE)


def authorize(db, asset, project, environment, actor):
    check_member(db, actor)
    if not actor.key_id and not actor.machine:
        raise HTTPException(403, "APIの呼び出しには有効な認証情報が必要です")
    if asset.suspended:
        raise HTTPException(403, "管理者がこのAPIへのアクセスを一時停止しています")
    grant = db.get(Access, right_id(asset.id, project, environment))
    if actor.key_id:
        k = db.get(PortalKey, actor.key_id)
        scopes = json.loads(k.scopes) if k else []
        if not k or k.revoked or k.project != project or (scopes and asset.id not in scopes):
            raise HTTPException(403, "このAPIはキーの対象外です")
    permitted = grant is not None and grant.status == "approved"
    if not permitted and not actor.machine and not actor.key_shared:
        own = db.get(Access, right_id(asset.id, project, environment, actor.subject))
        permitted = own is not None and own.status == "approved"
    context = {
        "approved": permitted,
        "member": project in actor.projects,
        "personal": not actor.machine and project == private_project(actor.subject),
        "audience": allowed_audience(asset, actor),
        "stopped": stopped(db, actor, project),
    }
    result = is_authorized(
        {
            "principal": {"type": "Caller", "id": actor.subject},
            "action": {"type": "Action", "id": "invoke"},
            "resource": {"type": "Product", "id": asset.id},
            "context": context,
        },
        POLICIES,
        [],
        SCHEMA,
    )
    if not result.allowed or result.diagnostics.errors:
        raise HTTPException(403, "この環境での利用が許可されていません")
