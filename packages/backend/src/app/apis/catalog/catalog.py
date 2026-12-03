"""商品カタログを検索する。"""

from app.core.catalog import asset_tags, listing
from app.core.catalog_rank import rank_assets
from app.core.catalog_visibility import visible_collection
from app.dependencies import DB, User
from app.schemas.catalog.fields import Env
from app.schemas.catalog.listings import CatalogPage, Listing
from app.schemas.errors import domain_errors
from fastapi import APIRouter, Query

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
    rows = collection(db, actor, inventory, q, environment)
    available_tags = sorted({label for row in rows for label in asset_tags(row)})
    if tag:
        rows = [row for row in rows if tag in asset_tags(row)]
    size = 12
    page = min(page, max(1, (len(rows) + size - 1) // size))
    return CatalogPage(
        items=[listing(a) for a in rows[(page - 1) * size : page * size]],
        page=page,
        page_size=size,
        available_tags=available_tags,
        total=len(rows),
    )
