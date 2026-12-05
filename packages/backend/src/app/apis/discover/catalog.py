"""商品カタログを検索する。"""

from app.core.access_visibility import own_grants
from app.core.catalog import asset_tags, listing
from app.core.catalog_rank import rank_assets
from app.core.catalog_visibility import page_candidates, visible_collection
from app.dependencies import DB, User
from app.schemas.catalog.fields import Env
from app.schemas.catalog.listings import CatalogPage, Listing
from app.schemas.errors import domain_errors
from fastapi import APIRouter, Query
from sqlalchemy import select
from tsugite_db.models import Access

router = APIRouter()


def collection(db, actor, inventory, q, environment=None):
    return rank_assets(visible_collection(db, actor, inventory, environment, spec=bool(q.strip())), q)


#: カタログのAPIを検索する
@router.get("/apis", responses=domain_errors(401), response_model=list[Listing], operation_id="catalog")
def catalog(
    actor: User,
    db: DB,
    #: 検索キーワード
    q: str = Query("", max_length=120),
    #: 自分が提供するAPIを検索するか
    inventory: bool = False,
    #: 完全一致で検索する商品タグ
    tag: str = Query("", max_length=40),
):
    return [listing(a) for a in collection(db, actor, inventory, q) if not tag or tag in asset_tags(a)]


#: カタログのAPIをページ単位で取得する
@router.get("/catalog-page", response_model=CatalogPage, operation_id="catalogPage")
def catalog_page(
    actor: User,
    db: DB,
    #: 検索キーワード
    q: str = Query("", max_length=120),
    #: 自分が提供するAPIを検索するか
    inventory: bool = False,
    #: 提供環境
    environment: Env | None = None,
    #: 完全一致で検索する商品タグ
    tag: str = Query("", max_length=40),
    #: ページ番号
    page: int = Query(1, ge=1, le=1000000),
):
    size = 12
    candidates = page_candidates(db, actor, inventory, environment, q)
    available_tags = set()
    ordered = rank_assets(candidates, q) if q.strip() else candidates
    total = 0
    selected = []
    tail = []
    for candidate in ordered:
        labels = asset_tags(candidate)
        available_tags.update(labels)
        if tag and tag not in labels:
            continue
        if total % size == 0:
            tail = []
        tail.append(candidate.id)
        if total // size + 1 == page:
            selected.append(candidate.id)
        total += 1
    if not selected:
        page = max(1, (total + size - 1) // size)
        selected = tail
    items = (
        {
            row.id: listing(row)
            for row in visible_collection(db, actor, inventory, environment, keys=selected)
        }
        if selected
        else {}
    )
    statuses: dict[str, list[str]] = {}
    if items and not inventory:
        grants = (
            select(Access.asset_id, Access.status)
            .distinct()
            .where(
                own_grants(actor), Access.asset_id.in_(items), Access.status.in_(("approved", "pending"))
            )
            .order_by(Access.asset_id, Access.status)
        )
        for key, status in db.execute(grants):
            statuses.setdefault(key, []).append(status)
    return CatalogPage(
        statuses=statuses,
        items=[items[key] for key in selected if key in items],
        page=page,
        page_size=size,
        available_tags=sorted(available_tags),
        total=total,
    )
