"""所属と公開条件から商品の閲覧範囲を判定する。"""

from app.core.diagnostics import asset_object
from app.core.workspace import allowed_audience
from sqlalchemy import select
from sqlalchemy.orm import defer, load_only, raiseload
from tsugite_db.models import Asset


def catalog_statement(actor, inventory):
    return select(Asset).where(
        Asset.removed_at.is_(None),
        Asset.owner.in_(actor.owners) if inventory else Asset.published.is_(True),
    )


def visible_collection(db, actor, inventory=False, environment=None, *, spec=False, keys=None):
    stmt = catalog_statement(actor, inventory)
    if keys is not None:
        stmt = stmt.where(Asset.id.in_(keys))
    if not spec:
        stmt = stmt.options(defer(Asset.spec))
    return [
        a
        for a in db.scalars(stmt)
        if allowed_audience(a, actor) and (not environment or environment in asset_object(a, "targets"))
    ]


def page_candidates(db, actor, inventory, environment, query):
    """閲覧条件・順位・タグに必要な列だけを読み、商品本文は選択後に取得する。"""
    fields = [Asset.id, Asset.name, Asset.owner, Asset.policy, Asset.tags]
    if environment:
        fields.append(Asset.targets)
    if query.strip():
        fields.extend((Asset.spec, Asset.summary))
    statement = catalog_statement(actor, inventory).options(load_only(*fields), raiseload(Asset.route))
    if not query.strip():
        statement = statement.order_by(Asset.name, Asset.id)
    return (
        asset
        for asset in db.scalars(statement).yield_per(256)
        if allowed_audience(asset, actor)
        and (not environment or environment in asset_object(asset, "targets"))
    )
