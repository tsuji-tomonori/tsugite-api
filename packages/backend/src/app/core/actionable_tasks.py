"""現在の利用者が処理できる審査段階と問い合わせを数える。"""

import json

from app.core.offers import can_review
from app.core.publication import reviewer
from app.core.task_assignment import access_tasks, publication_tasks
from sqlalchemy import func, or_, select
from sqlalchemy.orm import defer, raiseload
from tsugite_db.models import Access, Asset, Inquiry


def actionable_count(db, actor):
    waiting = (
        (Inquiry.subject == actor.subject)
        & Inquiry.answer.is_not(None)
        & Inquiry.awaiting_confirmation.is_(True)
    )
    if actor.admin:
        waiting = or_(waiting, Inquiry.answered_at.is_(None) & Inquiry.answer.is_(None))
    count = db.scalar(select(func.count(Inquiry.id)).where(waiting)) or 0

    def eligible(stages):
        return sum(
            1 for stage in stages if not stage.get("subject") or stage["subject"] == actor.subject
        )

    assets = (
        select(Asset)
        .options(defer(Asset.spec), raiseload(Asset.route))
        .where(
            Asset.published.is_(False),
            Asset.removed_at.is_(None),
            Asset.publication_request.is_not(None),
        )
    )
    for asset in db.scalars(assets):
        if reviewer(asset, actor):
            count += eligible(
                publication_tasks(asset.id, json.loads(asset.publication_request), actor, asset.owner)
            )
    grants = (
        select(Access, Asset)
        .join(Asset, Asset.id == Access.asset_id)
        .options(defer(Asset.spec), raiseload(Asset.route))
        .where(Access.status == "pending", Asset.removed_at.is_(None))
    )
    for grant, asset in db.execute(grants):
        if can_review(db, actor, asset, grant):
            count += eligible(access_tasks(grant, actor, asset.owner))
    return count
