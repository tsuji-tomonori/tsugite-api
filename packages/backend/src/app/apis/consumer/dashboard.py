"""利用者のダッシュボードを集計する。"""

from datetime import UTC, datetime, timedelta

from app.apis.organization.directory import visible
from app.apis.tasks.notifications import unread
from app.core.workspace import allowed_audience
from app.dependencies import DB, User
from app.outputs.observability import Dashboard
from app.schemas.errors import domain_errors
from fastapi import APIRouter
from sqlalchemy import func, or_, select
from sqlalchemy.orm import load_only
from tsugite_db.models import Access, AccessLog, Asset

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
