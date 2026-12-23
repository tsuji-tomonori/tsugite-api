"""新しい商品を登録する。"""

import json
from uuid import NAMESPACE_URL, uuid5

from app.core.catalog import asset_tags, event, listing, record
from app.core.change_preview import definition_changes, edit_scope
from app.core.diagnostics import asset_object
from app.core.grant_decisions import close_grant
from app.core.offers import normalize_offers, require_environment_lifetime_writes
from app.core.product_tags import classify, tag_dictionary, validate_manual_tags
from app.core.provider_inquiry_assignments import revoke_for_asset
from app.core.publication import resolve_person, validate_flow, validate_steps
from app.core.releases import record_release
from app.core.spec_validation import parse_source, validate_definition
from app.core.workspace import resolve_target, units, workspace_targets
from app.dependencies import DB, User
from app.integrations.spec_archive import archive_spec, canonical
from app.outputs.common import Deleted
from app.outputs.preflight import ChangePreview
from app.schemas.catalog.definition import (
    DefinitionPreview,
    DefinitionSource,
    TagPreview,
    TagPreviewSource,
)
from app.schemas.catalog.listings import Listing
from app.schemas.catalog.registration import NewListing, Register
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import func, select
from tsugite_db.models import Access, Asset, AssetRoute, SpecRelease, now

router = APIRouter()


def assign_slug(db, asset: Asset, slug: str) -> None:
    if asset.route:
        if asset.route.slug != slug:
            raise HTTPException(409, "設定済みのAPI識別名は変更できません")
        return
    if db.scalar(select(AssetRoute.asset_id).where(AssetRoute.slug == slug)) is not None:
        raise HTTPException(409, "このAPI識別名はすでに使われています")
    asset.route = AssetRoute(slug=slug)


def validated_spec(data, db):
    if data.responsible:
        data.responsible = resolve_person(db, data.responsible)
    if data.offers is not None:
        departments = {offer.auto_department for offer in data.offers.values() if offer.auto_department}
        if departments:
            tree = units(db)
            if any(tree.get(key, {}).get("kind") != "department" for key in departments):
                raise HTTPException(422, "自動承認する申請者の部署を選んでください")
        for offer in data.offers.values():
            validate_flow(db, offer.flow)
            offer.steps = validate_steps(db, offer.steps)
        if data.offers.keys() - data.targets.keys():
            raise HTTPException(422, "利用条件には出品する環境を指定してください")
        if len(canonical(data.model_dump(exclude_none=True).get("offers"))) > 120000:
            raise HTTPException(422, "環境ごとの申請条件は合計120KB以内で指定してください")
    bindings = workspace_targets(db)
    for env, key in data.targets.items():
        if not resolve_target(bindings, key, data.owner, env):
            raise HTTPException(
                422, f"{env}の接続先には、割り当て済みの名前または公開HTTPS URLを指定してください"
            )
    return validate_definition(data.spec)


#: 商品に掲載するOpenAPI定義を検証する
@router.post(
    "/definition-preview",
    response_model=DefinitionPreview,
    responses=domain_errors(403),
    operation_id="previewDefinition",
)
def preview_definition(data: DefinitionSource, actor: User):
    return parse_source(data.source, data.json_file)


#: 入力中の商品情報から登録前にタグ候補を取得する
@router.post(
    "/tag-preview", response_model=TagPreview, responses=domain_errors(403), operation_id="previewTags"
)
def preview_tags(data: TagPreviewSource, actor: User, db: DB):
    spec = parse_source(data.source, data.json_file)["spec"] if data.source.strip() else {}
    return {"tags": classify(data.name, data.summary, spec, tag_dictionary(db).definitions)}


#: APIをカタログに登録する
@router.post(
    "/apis",
    responses=domain_errors(403, 409, 503),
    response_model=Listing,
    status_code=201,
    operation_id="register",
)
def register(data: NewListing, request: Request, actor: User, db: DB):
    validate_manual_tags(db, data.tags)
    spec = validated_spec(data, db)
    offers = normalize_offers(data.model_dump(exclude_none=True).get("offers") or {})
    require_environment_lifetime_writes({}, offers, data.targets)
    row = Asset(
        id=uuid5(NAMESPACE_URL, f"tsugite:asset:{data.owner}/{data.slug}").hex,
        name=data.name,
        summary=data.summary,
        tags=json.dumps(data.tags, ensure_ascii=False),
        owner=data.owner,
        responsible=data.responsible,
        base_path=data.base_path,
        targets=json.dumps(data.targets),
        spec=spec,
        offers=json.dumps(offers, ensure_ascii=False),
        release_note=data.release_note,
        published=False,
    )
    if data.version_of:
        parent = record(db, data.version_of)
        if parent.owner != data.owner or parent.owner not in actor.owners:
            raise HTTPException(403, "同じ提供プロジェクトの商品を選んでください")
        if not parent.published:
            raise HTTPException(409, "公開済みの商品を選んでください")
        parent.version_root = parent.version_root or parent.id
        row.version_root = parent.version_root
        row.policy = parent.policy
    assign_slug(db, row, data.slug)
    db.add(row)
    db.flush()
    archive_spec(row.id, data.spec)
    event(db, request, actor, row, "register", row.owner)
    db.commit()
    return listing(row)


#: 編集案で終了する環境別の利用権と申請、OpenAPIの差分を確認する
@router.post(
    "/apis/{key}/change-preview",
    response_model=ChangePreview,
    responses=domain_errors(403, 404, 409, 503),
    operation_id="previewListingChange",
)
def preview_change(
    #: 商品の識別子
    key: str,
    #: 編集を始めた版
    revision: int,
    data: Register,
    actor: User,
    db: DB,
):
    row = record(db, key)
    if data.owner != row.owner:
        raise HTTPException(403)
    if revision != row.revision:
        raise HTTPException(409, "別の変更が入りました。編集画面を開き直してください")
    validate_manual_tags(db, data.tags, asset_tags(row))
    validated_spec(data, db)
    structural, changed, _ = edit_scope(row, data)
    environments = asset_object(row, "targets").keys() | data.targets.keys()
    counts = {env: {"approved": 0, "pending": 0} for env in environments}
    for env, status, total in db.execute(
        select(Access.environment, Access.status, func.count())
        .where(Access.asset_id == key, Access.status.in_(("approved", "pending")))
        .group_by(Access.environment, Access.status)
    ):
        if structural or env in changed:
            counts.setdefault(env, {"approved": 0, "pending": 0})[status] = total
    return dict(environments=counts, **definition_changes(asset_object(row, "spec"), data.spec))


#: APIの登録内容を更新する
@router.put("/apis/{key}", responses=domain_errors(403, 409, 503), response_model=Listing)
def edit(
    #: カタログ掲載APIの識別子
    key: str,
    #: 変更前の版番号
    revision: int,
    data: Register,
    request: Request,
    actor: User,
    db: DB,
):
    row = record(db, key)
    if data.owner != row.owner:
        raise HTTPException(403)
    if row.revision != revision:
        raise HTTPException(409, "別の変更が入りました")
    validate_manual_tags(db, data.tags, asset_tags(row))
    spec = validated_spec(data, db)
    row.publication_request = None
    if "responsible" in data.model_fields_set and row.responsible != data.responsible:
        row.responsible = data.responsible
        row.published = False
    if data.slug is not None:
        assign_slug(db, row, data.slug)
        db.flush()
    structural, changed, offers = edit_scope(row, data)
    if (
        structural
        and row.version_root
        and db.scalar(select(SpecRelease.number).where(SpecRelease.asset_id == row.id).limit(1))
    ):
        raise HTTPException(
            409, "並行提供中の公開版は仕様・接続先を固定しています。新版を登録してください"
        )
    if row.published and (structural or data.release_note != (row.release_note or "")):
        record_release(db, row)
    if structural:
        archive_spec(row.id, data.spec)
        row.published = False
        close_rights(db, request, actor, row, "接続先または仕様が変更されました")
    elif changed:
        close_rights(db, request, actor, row, "この環境の利用条件が変更されました", changed)
    if changed or data.release_note != (row.release_note or ""):
        row.published = False
    row.offers = json.dumps(offers, ensure_ascii=False)
    if "tags" in data.model_fields_set and data.tags != asset_tags(row):
        row.auto_classified = False
        row.tags = json.dumps(data.tags, ensure_ascii=False)
    row.release_note = data.release_note
    row.name, row.summary, row.spec, row.targets, row.base_path = (
        data.name,
        data.summary,
        spec,
        json.dumps(data.targets),
        data.base_path,
    )
    event(
        db,
        request,
        actor,
        row,
        "edit",
        row.owner,
        detail="仕様変更・再公開待ち" if structural else "掲載内容更新",
    )
    db.commit()
    return listing(row)


def close_rights(db, request, actor, row, reason, environments=None):
    for right in db.scalars(
        select(Access).where(Access.asset_id == row.id, Access.status.in_(("approved", "pending")))
    ):
        if environments is not None and right.environment not in environments:
            continue
        action = close_grant(right, reason)
        event(db, request, actor, row, action, right.project, right.environment, reason)


#: APIをカタログから削除する（論理削除）
@router.delete("/apis/{key}", responses={**domain_errors(409), 200: {"model": Deleted}})
def delete(
    #: カタログ掲載APIの識別子
    key: str,
    #: 変更前の版番号
    revision: int,
    request: Request,
    actor: User,
    db: DB,
):
    row = record(db, key)
    if revision != row.revision:
        raise HTTPException(409)
    revoke_for_asset(db, row)
    row.removed_at = now()
    row.published = False
    close_rights(db, request, actor, row, "APIが削除されました")
    event(db, request, actor, row, "delete", row.owner, detail=row.name)
    db.commit()
    return {"deleted": True}
