"""利用者のダッシュボードを集計する。"""

from datetime import UTC, datetime, timedelta
from typing import get_args

from app.apis.organization.directory import visible
from app.apis.tasks.notifications import unread
from app.authorization.invocation import permits_access_right
from app.core.access_visibility import own_grants
from app.core.credential_policy import individual, operations, scoped_individual
from app.core.diagnostics import asset_object
from app.core.metadata import PROJECT
from app.core.version_lifecycle import expired_at_snapshot
from app.core.workspace import allowed_audience, resolve_target, stopped, units, workspace_targets
from app.dependencies import DB, User
from app.outputs.observability import ActiveAccessRightCount, Dashboard
from app.schemas.catalog.fields import Env
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import load_only
from tsugite_db.models import Access, AccessLog, Asset, now

router = APIRouter()


#: ダッシュボードの件数を集計する
@router.get("/dashboard", responses={**domain_errors(403), 200: {"model": Dashboard}})
def dashboard(actor: User, db: DB):
    assets = select(func.count(Asset.id)).where(Asset.removed_at.is_(None))
    rights = (
        select(func.count(Access.id))
        .join(Asset, Asset.id == Access.asset_id)
        .where(Asset.removed_at.is_(None))
    )
    if not actor.admin and not actor.auditor:
        rights = rights.where(
            or_(
                Asset.owner.in_(actor.owners),
                Access.subject == actor.subject,
                Access.subject.is_(None) & Access.project.in_(actor.projects),
            )
        )
    calls = visible(
        select(func.count(AccessLog.request_id)).where(
            AccessLog.at >= datetime.now(UTC) - timedelta(days=1)
        ),
        actor,
    )
    return {
        "published": sum(
            1
            for a in db.scalars(
                select(Asset)
                .options(load_only(Asset.owner, Asset.policy))
                .where(Asset.removed_at.is_(None), Asset.published.is_(True))
            )
            if allowed_audience(a, actor)
        ),
        "inventory": db.scalar(assets if actor.admin else assets.where(Asset.owner.in_(actor.owners))),
        "pending": db.scalar(rights.where(Access.status == "pending")),
        "approved": db.scalar(rights.where(Access.status == "approved")),
        "calls": db.scalar(calls),
        "errors": db.scalar(calls.where(AccessLog.status >= 400)),
        "unread": unread(db, actor),
    }


#: 選んだ所属プロジェクトで本人の利用条件を満たすAPI版・環境を数える
@router.get(
    "/dashboard/active-entitlements",
    response_model=ActiveAccessRightCount,
    responses=domain_errors(403),
    operation_id="dashboardActiveEntitlements",
)
def active_access_right_count(
    actor: User,
    db: DB,
    #: 本人が現在所属している利用プロジェクトの識別子
    project: str = Query(min_length=1, max_length=64),
) -> ActiveAccessRightCount:
    if project not in actor.projects or units(db).get(project, {}).get("kind") != PROJECT:
        raise HTTPException(403, "現在所属するプロジェクトを選んでください")
    as_of = now()
    organization_stopped = stopped(db, actor, project)
    candidates = (
        select(Access.asset_id, Access.environment)
        .where(
            Access.project == project,
            Access.status == "approved",
            Access.environment.in_(get_args(Env)),
            own_grants(actor),
        )
        .distinct()
        .subquery()
    )
    rows = db.execute(
        select(Asset, candidates.c.environment)
        .join(candidates, candidates.c.asset_id == Asset.id)
        .where(Asset.removed_at.is_(None), Asset.suspended.is_not(True))
        .order_by(Asset.id)
        .options(
            load_only(
                Asset.id,
                Asset.owner,
                Asset.policy,
                Asset.retirements,
                Asset.targets,
                Asset.spec,
                Asset.version_root,
            )
        )
    )
    targets = workspace_targets(db)
    active_count = 0
    active_products: set[str] = set()
    previous = ""
    can_use = False
    effective_operations: set[str] = set()
    for asset, environment in rows:
        if asset.id != previous:
            previous = asset.id
            can_use = permits_access_right(
                asset, project, actor, approved=True, organization_stopped=organization_stopped
            )
            effective_operations = set()
            if can_use:
                allowed = individual(db, asset.id, actor.subject)
                effective_operations = set(operations(asset))
                if allowed is not None:
                    effective_operations.intersection_update(allowed)
        scoped = (
            scoped_individual(db, asset.id, environment, project, actor.subject)
            if effective_operations
            else None
        )
        if (
            effective_operations
            and (scoped is None or not effective_operations.isdisjoint(scoped))
            and not expired_at_snapshot(asset, environment, at=as_of)
            and resolve_target(
                targets, asset_object(asset, "targets").get(environment), asset.owner, environment
            )
        ):
            active_count += 1
            active_products.add(asset.version_root or asset.id)
    return {"active_count": active_count, "active_product_count": len(active_products), "as_of": as_of}
