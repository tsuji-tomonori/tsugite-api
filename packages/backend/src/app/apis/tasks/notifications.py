"""ポータルの通知を配信・取得する。"""

from app.apis.organization.members import projects
from app.core.actionable_tasks import actionable_count
from app.core.catalog import event, record
from app.core.pagination import include_total
from app.core.workspace import private_project
from app.dependencies import DB, User
from app.outputs.common import Identifier
from app.outputs.notifications import Badge, Inbox, Read
from app.schemas.base import database_time
from app.schemas.errors import domain_errors
from app.schemas.notifications import Message, TaskReview
from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased
from tsugite_db.models import Access, Asset, Event, Notice, NoticeRead

router = APIRouter()


def mailbox(actor):
    return or_(
        Notice.project == "*",
        Notice.project.in_(actor.projects | {private_project(actor.subject)}),
        Notice.sender == actor.subject,
    )


def unread_query(actor):
    return ~exists().where(NoticeRead.notice_id == Notice.id, NoticeRead.subject == actor.subject)


def unread(db, actor):
    return db.scalar(select(func.count(Notice.id)).where(mailbox(actor), unread_query(actor))) or 0


#: 受信した通知を一覧する
@router.get("/notifications", responses={200: {"model": Inbox}})
def inbox(
    actor: User,
    db: DB,
    #: 先頭から読み飛ばす件数
    offset: int = Query(0, ge=0),
):
    records = db.execute(
        select(Notice, unread_query(actor))
        .where(mailbox(actor))
        .order_by(Notice.at.desc(), Notice.id.desc())
        .offset(offset)
        .limit(30)
    )
    total, unseen = db.execute(
        select(func.count(Notice.id), func.count(Notice.id).filter(unread_query(actor))).where(
            mailbox(actor)
        )
    ).one()
    return {
        "total": total,
        "unread": unseen,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "body": n.body,
                "project": n.project,
                "sender": n.sender,
                **({"asset_id": n.asset_id} if n.asset_id else {}),
                "at": database_time(n.at),
                "unread": is_new,
            }
            for n, is_new in records
        ],
    }


#: 未読の通知件数を取得する
@router.get("/notifications/count", responses={200: {"model": Badge}})
def badge(actor: User, db: DB):
    return {"unread": unread(db, actor), "actionable": actionable_count(db, actor)}


#: 利用者に通知を送る
@router.post(
    "/notifications",
    status_code=201,
    responses={
        **domain_errors(403),
        201: {"model": Identifier, "description": "送信した通知の識別子（id）"},
    },
)
def send(data: Message, request: Request, actor: User, db: DB):
    if not actor.admin and not actor.owners:
        raise HTTPException(403)
    if actor.admin:
        if data.project != "*" and data.project not in projects(db):
            raise HTTPException(422, "送信先プロジェクトを確認してください")
        db.add(
            Event(
                actor=actor.subject,
                owner="",
                project=data.project,
                asset_id="",
                environment="",
                action="notify",
                detail=data.title,
                request_id=request.state.request_id,
            )
        )
    else:
        asset = record(db, data.asset_id)
        if asset.owner not in actor.owners or not db.scalar(
            select(Access.id).where(Access.asset_id == asset.id, Access.project == data.project).limit(1)
        ):
            raise HTTPException(403, "提供中のAPIに申請したプロジェクトを選んでください")
        event(db, request, actor, asset, "notify", data.project, detail=data.title)
    n = Notice(
        sender=actor.subject,
        title=data.title,
        body=data.body,
        project=data.project,
        asset_id=data.asset_id,
    )
    db.add(n)
    db.commit()
    return {"id": n.id}


#: 通知を既読にする
@router.put("/notifications/{key}/read", responses={**domain_errors(404), 200: {"model": Read}})
def mark_read(
    #: 既読にする通知の識別子
    key: str,
    actor: User,
    db: DB,
):
    if not db.scalar(select(Notice.id).where(Notice.id == key, mailbox(actor))):
        raise HTTPException(404)
    if not db.get(NoticeRead, (key, actor.subject)):
        db.add(NoticeRead(notice_id=key, subject=actor.subject))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not db.get(NoticeRead, (key, actor.subject)):
                raise
    return {"read": True}


#: 自分が手動で審査した段階を新しい順に取得する
@router.get("/task-reviews", response_model=list[TaskReview], operation_id="taskReviews")
def task_reviews(
    actor: User,
    db: DB,
    response: Response,
    #: 先頭から読み飛ばす件数
    offset: int = Query(0, ge=0),
    #: ページ選択用の総件数を応答ヘッダーに含めるか
    numbered: bool = False,
):
    statement = personal_reviews(actor)
    rows = db.execute(statement.offset(offset).limit(21)).mappings().all()
    if numbered:
        include_total(db, response, statement.with_only_columns(Event.id), offset, 21, len(rows))
    return rows


def personal_reviews(actor):
    submitted = aliased(Event)
    automatic = exists().where(
        submitted.action == "apply",
        submitted.request_id == Event.request_id,
        submitted.asset_id == Event.asset_id,
        submitted.actor == Event.actor,
    )
    released = exists().where(
        submitted.action == "publish",
        submitted.asset_id == Event.asset_id,
        submitted.request_id == Event.request_id,
    )
    final = (Event.action != "step.approve") & ((Event.action != "publication.approve") | released)
    return (
        select(
            Event.id,
            Event.at,
            Asset.name,
            Event.action,
            Event.detail,
            Event.project,
            Event.environment,
            Event.review_applicant,
            Event.review_purpose,
            Event.review_scope,
            Event.review_next_stage,
            final.label("final"),
        )
        .join(Asset, Asset.id == Event.asset_id)
        .where(
            Event.actor == actor.subject,
            Event.action.in_(
                ("approve", "reject", "step.approve", "publication.approve", "publication.reject")
            ),
            ~((Event.action == "approve") & automatic),
        )
        .order_by(Event.at.desc(), Event.id.desc())
    )
