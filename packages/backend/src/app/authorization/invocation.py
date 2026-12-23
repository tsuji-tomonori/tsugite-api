"""ゲートウェイと転送直前の双方で最新の利用権をCedarに照合する。"""

from cedarpy import Schema, is_authorized
from fastapi import HTTPException
from tsugite_db.models import Access, PortalKey

from app.authorization.load import policies
from app.core.auth import check_member
from app.core.catalog import right_id
from app.core.credential_policy import stored_scope
from app.core.version_lifecycle import expired
from app.core.workspace import allowed_audience, private_project, stopped

SCHEMA_TEXT = (
    'entity Caller; entity Product; action "invoke" appliesTo { principal: Caller, resource: Product, '
    "context: { approved: Bool, member: Bool, personal: Bool, audience: Bool, stopped: Bool } };"
)
SCHEMA = Schema.from_str(SCHEMA_TEXT)


def authorize(db, asset, project, environment, actor):
    check_member(db, actor)
    if not actor.key_id and not actor.machine:
        raise HTTPException(403, "APIの呼び出しには有効な認証情報が必要です")
    if asset.suspended:
        raise HTTPException(403, "管理者がこのAPIへのアクセスを一時停止しています")
    grant = db.get(Access, right_id(asset.id, project, environment))
    if actor.key_id:
        k = db.get(PortalKey, actor.key_id)
        if not k or k.revoked or k.project != project:
            raise HTTPException(403, "このAPIはキーの対象外です")
        scopes, scoped = stored_scope(k)
        if scopes and asset.id not in scopes:
            raise HTTPException(403, "このAPIはキーの対象外です")
        if scoped is not None and scoped.get(asset.id) != environment:
            raise HTTPException(403, "この認証情報では対象環境を利用できません")
    effective = grant if grant is not None and grant.status == "approved" else None
    if effective is None and not actor.machine and not actor.key_shared:
        own = db.get(Access, right_id(asset.id, project, environment, actor.subject))
        if own is not None and own.status == "approved":
            effective = own
    if not permits_access_right(
        asset,
        project,
        actor,
        approved=effective is not None,
        organization_stopped=stopped(db, actor, project),
    ):
        raise HTTPException(403, "この環境での利用が許可されていません")
    if expired(asset, environment):
        raise HTTPException(410, "この環境での旧版の提供は終了しました")
    return effective


def permits_access_right(asset, project, actor, *, approved: bool, organization_stopped: bool) -> bool:
    """承認、所属、公開範囲と所属の停止を、呼び出しと利用権集計で同じ規則に照合する。"""
    context = {
        "approved": approved,
        "member": project in actor.projects,
        "personal": not actor.machine and project == private_project(actor.subject),
        "audience": allowed_audience(asset, actor),
        "stopped": organization_stopped,
    }
    result = is_authorized(
        {
            "principal": {"type": "Caller", "id": actor.subject},
            "action": {"type": "Action", "id": "invoke"},
            "resource": {"type": "Product", "id": asset.id},
            "context": context,
        },
        policies("invocation", SCHEMA),
        [],
        SCHEMA,
    )
    return result.allowed and not result.diagnostics.errors
