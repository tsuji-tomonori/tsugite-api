"""提供商品と担当組織から、取り消せる利用権を取得する。"""

from app.apis.organization.directory import federated_members, roster
from app.core.member_profiles import directory_profiles
from app.core.metadata import BUILTIN_FIELDS
from app.core.workspace import ancestry, private_project, units
from app.dependencies import DB, User
from app.schemas.catalog.access import ManagedGrant
from app.schemas.errors import domain_errors
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select
from tsugite_db.models import Access, Asset

router = APIRouter()


def managed_grants(db, actor, *, grant=None, owner=None):
    tree = units(db)
    managed = {
        key
        for key, unit in tree.items()
        if unit["kind"] in BUILTIN_FIELDS and actor.leads & ancestry(tree, [key])
    }
    scope = or_(Asset.owner.in_(actor.owners), Access.project.in_(managed))
    if managed and (
        grant is None
        or (
            owner not in actor.owners
            and grant.subject
            and grant.project == private_project(grant.subject)
        )
    ):
        _, members = roster(db, current_groups=True)
        try:
            for lead in actor.leads:
                if not (actor.leads & (ancestry(tree, [lead]) - {lead})):
                    members.extend(federated_members(db, tree, lead, members))
        except (BotoCoreError, ClientError) as exc:
            raise HTTPException(503, "所属を確認できませんでした。再度お試しください") from exc
        personal = {private_project(m["subject"]) for m in members if m["unit_id"] in managed}
        scope = or_(scope, Access.subject.is_not(None) & Access.project.in_(personal))
    return (
        select(
            Access.id,
            Access.revision,
            Access.project,
            Access.environment,
            Access.subject,
            Asset.name.label("asset_name"),
        )
        .join(Asset, Asset.id == Access.asset_id)
        .where(Asset.removed_at.is_(None), scope)
    )


#: 管理する商品の利用権と担当組織で利用中の権限を一覧する
@router.get(
    "/managed-grants",
    response_model=list[ManagedGrant],
    responses=domain_errors(503),
    operation_id="managedGrants",
)
def list_managed_grants(actor: User, db: DB):
    rows = (
        db.execute(
            managed_grants(db, actor)
            .where(Access.status == "approved")
            .order_by(Asset.name, Access.project, Access.environment, Access.id)
        )
        .mappings()
        .all()
    )
    profiles = directory_profiles(db, (r.subject for r in rows if r.subject))
    tree = units(db)
    result = []
    for row in rows:
        profile = profiles.get(row.subject)
        holder = (profile.display_name or profile.full_name) if profile else None
        project_name = (
            "個人専用"
            if row.subject and row.project == private_project(row.subject)
            else tree.get(row.project, {}).get("name", row.project)
        )
        result.append({**row, "holder_name": holder or row.subject, "project_name": project_name})
    return result
