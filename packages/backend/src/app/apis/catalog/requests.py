"""利用申請を一覧表示する。"""

from app.core.offers import can_review
from app.core.publication import reviewable
from app.core.review_flow import node_states
from app.core.task_assignment import access_tasks
from app.dependencies import DB, User
from app.schemas.catalog.access import Right
from app.schemas.catalog.tasks import TaskStage
from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import defer
from tsugite_db.models import Access, Asset, Event

router = APIRouter()


#: APIの利用申請を一覧する
@router.get("/requests", response_model=list[Right], operation_id="requests")
def requests(
    actor: User,
    db: DB,
    #: 受け取った利用申請を表示するか
    incoming: bool = False,
    #: 対象APIの識別子
    asset_id: str = "",
):
    return visible_requests(actor, db, incoming, asset_id)


def visible_requests(actor, db, incoming, asset_id="", key=None):
    last_decision = (
        select(Event.detail)
        .where(
            Event.asset_id == Access.asset_id,
            Event.project == Access.project,
            Event.environment == Access.environment,
            Event.action.in_(("approve", "reject", "withdraw", "revoke")),
        )
        .order_by(Event.at.desc(), Event.id.desc())
        .limit(1)
        .scalar_subquery()
    )
    stmt = select(Access, Asset, last_decision).join(Asset, Asset.id == Access.asset_id)
    stmt = stmt.where(Asset.removed_at.is_(None))
    if not incoming:
        stmt = stmt.where(
            (Access.subject == actor.subject)
            | (Access.subject.is_(None) & Access.project.in_(actor.projects))
        )
    elif not actor.leads:
        stmt = stmt.where(Asset.owner.in_(actor.owners) | (Access.status == "pending"))
    stmt = stmt.options(defer(Asset.spec))
    if key is not None:
        stmt = stmt.where(Access.id == key)
    if asset_id:
        stmt = stmt.where(Access.asset_id == asset_id)
    return [
        Right.model_validate(row).model_copy(
            update={
                "application": {**row.application, "states": node_states(row.application)}
                if row.application.get("flow")
                else row.application,
                "reviewable": reviewable(row.application, actor, asset.owner)
                if incoming and row.status == "pending" and row.application.get("flow")
                else [],
                "tasks": [TaskStage(**task) for task in access_tasks(row, actor, asset.owner)]
                if incoming and row.status == "pending"
                else [],
                "asset_name": asset.name,
                "decision_reason": (row.decision_note or (reason if not row.applicant else None))
                if row.status != "pending"
                else None,
            }
        )
        for row, asset, reason in db.execute(
            stmt.order_by(Asset.name, Access.project, Access.environment)
        )
        if not incoming
        or (row.status != "pending" and asset.owner in actor.owners)
        or (row.status == "pending" and can_review(db, actor, asset, row))
    ]
