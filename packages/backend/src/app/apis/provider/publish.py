"""商品を公開する。"""

import json

from app.apis.organization.directory import audit
from app.core.catalog import event, listing, record
from app.core.diagnostics import asset_object
from app.core.product_tags import classify_publication
from app.core.publication import (
    publication_policy,
    review_progress,
    reviewable,
    reviewer,
    validate_flow,
    validate_steps,
)
from app.core.releases import record_release
from app.core.review_flow import pending_nodes, select_node, start_flow
from app.core.task_assignment import publication_position, publication_tasks, require_assignee, review_id
from app.core.workspace import resolve_target, workspace_targets
from app.dependencies import DB, User
from app.integrations.upstream import probe
from app.schemas.catalog.listings import Listing, ReviewListing
from app.schemas.catalog.publication import PublicationDecision, PublicationPolicy
from app.schemas.errors import domain_errors
from app.schemas.stop_reasons import StopReasonInput
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import defer
from tsugite_db.models import Asset, DirectoryTree, StopReason, now

router = APIRouter()


#: 管理者が対象APIの呼び出しを全環境で停止または再開する
@router.put("/apis/{key}/suspension", response_model=Listing, operation_id="set_suspension")
def set_suspension(
    #: 対象APIの識別子
    key: str,
    #: 全環境の呼び出しを停止するか
    suspended: bool,
    request: Request,
    actor: User,
    db: DB,
    data: StopReasonInput | None = None,
):
    asset = record(db, key)
    if bool(asset.suspended) != suspended:
        asset.suspended = suspended
        event(db, request, actor, asset, "invoke.suspend" if suspended else "invoke.resume")
        if suspended:
            db.add(
                StopReason(
                    kind="asset",
                    target=asset.id,
                    request_id=request.state.request_id,
                    reason=data.stop_reason if data else None,
                )
            )
        db.commit()
    return listing(asset)


#: APIの公開・掲載取り下げを切り替える
@router.put(
    "/apis/{key}/publication",
    responses=domain_errors(403, 404, 503),
    response_model=Listing,
    operation_id="publish",
)
def publish(
    #: カタログ掲載APIの識別子
    key: str,
    #: カタログで公開するか
    published: bool,
    request: Request,
    actor: User,
    db: DB,
):
    a = record(db, key)
    if published and not a.published and not a.publication_request:
        rules = publication_policy(db)
        state = {}
        steps = rules.steps
        if rules.flow:
            validate_flow(db, rules.flow)
            state = start_flow(
                [node.model_dump() for node in rules.flow],
                asset_object(a, "targets"),
                a.owner,
                actor.departments,
            )
            steps = [node.reviewer for i, node in enumerate(rules.flow) if i not in state["skipped"]]
        else:
            validate_steps(db, steps)
        if "department" in steps and not actor.departments:
            raise HTTPException(422, "公開申請には所属部署の登録が必要です")
        a.publication_request = json.dumps(
            {
                **state,
                "applicant": actor.subject,
                "submitted_at": now().isoformat(),
                "steps": steps,
                "remaining": steps,
                "departments": sorted(actor.departments),
                "guidelines": rules.guidelines,
            },
            ensure_ascii=False,
        )
        event(db, request, actor, a, "publication.submit", a.owner, detail=" → ".join(steps))
    elif not published and (a.published or a.publication_request):
        action = "unpublish" if a.published else "publication.withdraw"
        a.published = False
        a.publication_request = None
        event(db, request, actor, a, action, a.owner)
    db.commit()
    return listing(a)


#: 提供ガイドラインと公開に必要な承認順を取得する
@router.get("/publication-policy", response_model_exclude_none=True, response_model=PublicationPolicy)
def read_publication_policy(actor: User, db: DB):
    return publication_policy(db)


#: 管理者が提供ガイドラインと今後の公開申請の承認順を設定する
@router.put(
    "/publication-policy",
    response_model_exclude_none=True,
    response_model=PublicationPolicy,
    responses=domain_errors(409, 503),
)
def configure_publication_policy(data: PublicationPolicy, request: Request, actor: User, db: DB):
    validate_flow(db, data.flow)
    data.steps = validate_steps(db, data.steps)
    row = db.get(DirectoryTree, "publication")
    if data.revision != (row.revision if row else 0):
        raise HTTPException(409, "提供ガイドラインが更新されました。再読み込みしてください")
    encoded = data.model_dump_json(exclude={"revision"})
    if row is None:
        db.add(DirectoryTree(id="publication", units=encoded))
    else:
        row.units = encoded
    audit(
        db,
        actor,
        request,
        "publication.policy",
        "",
        " → ".join([node.reviewer for node in data.flow] if data.flow else data.steps),
    )
    db.commit()
    return publication_policy(db)


#: 自分が現在審査できる公開申請を一覧する
@router.get("/publication-requests", response_model=list[ReviewListing])
def publication_requests(actor: User, db: DB):
    return visible_publications(actor, db)


def visible_publications(actor, db, key=None):
    query = (
        select(Asset)
        .options(defer(Asset.spec))
        .where(Asset.publication_request.is_not(None), Asset.removed_at.is_(None))
    )
    return [
        ReviewListing(
            **listing(asset).model_dump(),
            **review_progress(state := json.loads(asset.publication_request), actor, asset.owner),
            tasks=publication_tasks(asset.id, state, actor, asset.owner),
        )
        for asset in db.scalars(query.where(Asset.id == key) if key is not None else query)
        if asset.publication_request and reviewer(asset, actor)
    ]


#: 公開申請の現在の段階を承認または却下する
@router.post(
    "/apis/{key}/publication-decisions",
    response_model=Listing,
    responses=domain_errors(403, 404, 409, 502, 503),
)
def decide_publication(
    #: 公開申請の対象商品
    key: str,
    data: PublicationDecision,
    request: Request,
    actor: User,
    db: DB,
):
    a = record(db, key)
    if not a.publication_request or data.revision != a.revision:
        raise HTTPException(409, "公開申請が更新されました。再読み込みしてください")
    if not reviewer(a, actor):
        raise HTTPException(403)
    pending = json.loads(a.publication_request)
    if pending.get("flow"):
        index = select_node(reviewable(pending, actor, a.owner), data.node)
        task_id = review_id(a.id, pending, index)
        stage = pending["flow"][index]["reviewer"]
        pending["completed"].append(index)
        pending["remaining"] = [pending["flow"][i]["reviewer"] for i in pending_nodes(pending)]
    else:
        index = publication_position(pending)
        task_id = review_id(a.id, pending, index)
        stage = pending["remaining"].pop(0)
    require_assignee(pending, index, actor)
    pending.get("assignments", {}).pop(str(index), None)
    a.publication_request = None
    event(
        db,
        request,
        actor,
        a,
        "publication.approve" if data.approved else "publication.reject",
        a.owner,
        detail=stage + " " + data.reason,
        event_id=task_id,
    )
    if data.approved and pending["remaining"]:
        a.publication_request = json.dumps(pending, ensure_ascii=False)
    elif data.approved:
        bindings = workspace_targets(db)
        for env, name in asset_object(a, "targets").items():
            target = resolve_target(bindings, name, a.owner, env)
            if not target:
                raise HTTPException(409, "接続設定を確認してください")
            probe(target)
        classify_publication(db, a)
        record_release(db, a)
        a.published = True
        event(db, request, actor, a, "publish", a.owner)
    db.commit()
    return listing(a)
