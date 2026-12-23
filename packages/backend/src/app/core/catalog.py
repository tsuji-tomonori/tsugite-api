"""商品情報の取得とカタログ操作を共通化する。"""

import json

from app.core.diagnostics import asset_object
from app.schemas.catalog.listings import Listing
from fastapi import HTTPException
from sqlalchemy.orm import Session
from tsugite_db.models import Asset, Event


def event(
    db,
    request,
    actor,
    asset,
    action,
    project="",
    environment="",
    detail="",
    *,
    event_id=None,
    review_snapshot=None,
):
    request.state.diagnostics = {**getattr(request.state, "diagnostics", {}), "asset_id": asset.id}
    db.add(
        Event(
            id=event_id,
            actor=actor.subject,
            target_subject=getattr(request.state, "target_subject_id", None),
            asset_id=asset.id,
            owner=asset.owner,
            project=project,
            environment=environment,
            action=action,
            detail=detail,
            request_id=request.state.request_id,
            **(review_snapshot or {}),
        )
    )


def record(db: Session, key: str) -> Asset:
    row = db.get(Asset, key)
    if row is None or row.removed_at is not None:
        raise HTTPException(404, "APIが見つかりません")
    return row


def asset_tags(row: Asset) -> list[str]:
    """既存の未分類商品を空のタグ一覧として読み込む。"""
    return json.loads(row.tags) if row.tags else []


def listing(row: Asset) -> Listing:
    pending = json.loads(row.publication_request) if row.publication_request else {}
    remaining = pending.get("remaining", [])
    total = len(pending["steps"]) if "steps" in pending else None
    return Listing(
        id=row.id,
        slug=row.route.slug if row.route else None,
        owner=row.owner,
        responsible=row.responsible,
        publication_stage=remaining[0] if remaining else None,
        publication_total=total,
        publication_position=len(pending["completed"]) + 1
        if pending.get("flow")
        else total - len(remaining) + 1
        if total is not None
        else None,
        name=row.name,
        summary=row.summary,
        tags=asset_tags(row),
        environments=list(asset_object(row, "targets")),
        published=row.published,
        revision=row.revision,
    )


def right_id(asset_id: str, project: str, environment: str, subject: str = "") -> str:
    from hashlib import sha256

    base = f"{asset_id}/{project}/{environment}"
    return base + "/" + sha256(subject.encode()).hexdigest()[:32] if subject else base


NEXT = {
    "approve": ("pending", "approved"),
    "reject": ("pending", "rejected"),
    "withdraw": ("pending", "withdrawn"),
    "revoke": ("approved", "revoked"),
}
