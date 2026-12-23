"""問い合わせと返信を受け付ける。"""

from uuid import UUID

from app.apis.organization.directory import audit
from app.core.member_profiles import directory_accounts, directory_profiles
from app.core.pagination import include_total
from app.dependencies import DB, User
from app.schemas.errors import domain_errors
from app.schemas.inquiries import (
    InquiryBoard,
    InquiryBoardLanes,
    InquiryRecord,
    InquiryReply,
    InquirySubmission,
)
from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import false, func, or_, select, true, union_all
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased
from tsugite_db.models import Inquiry, now

router = APIRouter()


def result(row, actor, sender_name=None):
    return InquiryRecord(
        inquiry_id=row.id,
        question=row.question,
        title=row.title,
        sender_name=sender_name if actor.admin else None,
        answer=row.answer,
        at=row.at,
        answered_at=row.answered_at,
        awaiting_confirmation=bool(row.awaiting_confirmation),
        own=row.subject == actor.subject,
    )


#: 運営への問い合わせを送信する
@router.post("/inquiries", responses=domain_errors(409), response_model=InquiryRecord, status_code=201)
def submit_inquiry(data: InquirySubmission, actor: User, db: DB):
    question = data.question.strip()
    if len(question) < 2:
        raise HTTPException(422, "問い合わせ内容を入力してください")
    key = data.inquiry_id.hex
    row = db.get(Inquiry, key)
    if row is None:
        row = Inquiry(id=key, subject=actor.subject, question=question, title=data.title)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            row = db.get(Inquiry, key)
            if row is None:
                raise
    if row.subject != actor.subject or row.question != question or row.title != data.title:
        raise HTTPException(409, "問い合わせ内容を確認してください")
    return result(row, actor)


#: 問い合わせ履歴を取得する
@router.get("/inquiries", responses=domain_errors(403), response_model=list[InquiryRecord])
def get_inquiries(
    actor: User,
    db: DB,
    response: Response,
    #: すべての利用者の問い合わせを表示するか
    incoming: bool = False,
    #: 回答済みまたは未回答の問い合わせだけを取得するか
    answered: bool | None = None,
    #: 先頭から読み飛ばす件数
    offset: int = Query(0, ge=0),
    #: ページ選択用の総件数を応答ヘッダーに含めるか
    numbered: bool = False,
):
    statement = inquiry_page(actor, incoming, answered, offset)
    rows = list(db.scalars(statement))
    if numbered:
        include_total(db, response, statement.with_only_columns(Inquiry.id), offset, 21, len(rows))
    names = inquiry_sender_names(db, (row.subject for row in rows)) if incoming else {}
    return [result(row, actor, names.get(row.subject)) for row in rows]


def inquiry_sender_names(db, subjects):
    """管理者が現在読める受付だけについて、メールや内部IDを返さず名前を照合する。"""
    subjects = set(subjects)
    accounts = directory_accounts(db, subjects)
    return {
        subject: profile.display_name or profile.full_name
        for subject, profile in directory_profiles(db, subjects).items()
        if subject not in accounts or not accounts[subject].deleted
    }


def visible_inquiries(actor, incoming):
    query = select(Inquiry)
    if incoming:
        if not actor.admin:
            raise HTTPException(403)
    else:
        query = query.where(Inquiry.subject == actor.subject)
    return query


def inquiry_page(actor, incoming, answered, offset):
    query = visible_inquiries(actor, incoming)
    if answered is not None:
        query = query.where(Inquiry.answer.is_not(None) if answered else Inquiry.answer.is_(None))
    order = Inquiry.answered_at if answered else Inquiry.at
    return query.order_by(order.desc(), Inquiry.id.desc()).offset(offset).limit(21)


#: タスクボードの問い合わせを状態別に同時取得する
@router.get(
    "/inquiry-board",
    responses=domain_errors(403),
    response_model=InquiryBoardLanes | InquiryBoard,
    operation_id="inquiryBoard",
)
def inquiry_board(
    actor: User,
    db: DB,
    #: すべての利用者の問い合わせを表示するか
    incoming: bool = False,
    #: 本人の作業に該当する問い合わせだけを集計するか
    actionable: bool = False,
    #: 未回答列で読み飛ばす件数
    open_offset: int = Query(0, ge=0),
    #: 回答済み列で読み飛ばす件数
    answered_offset: int = Query(0, ge=0),
    #: 確認待ち列で読み飛ばす件数。指定すると状態別の三列を返す
    awaiting_offset: int | None = Query(None, ge=0),
    #: 完了列で読み飛ばす件数
    completed_offset: int | None = Query(None, ge=0),
):
    opened = inquiry_page(actor, incoming, False, open_offset)
    pending = (opened.where(false()) if actionable and not incoming else opened).subquery()
    if awaiting_offset is not None or completed_offset is not None:
        visible = visible_inquiries(actor, incoming)
        if actionable:
            own_waiting = (Inquiry.subject == actor.subject) & Inquiry.awaiting_confirmation.is_(True)
            visible = visible.where(
                or_(Inquiry.answer.is_(None), own_waiting) if incoming else own_waiting
            )
        answered = visible.where(Inquiry.answer.is_not(None))
        waiting = answered.where(Inquiry.awaiting_confirmation.is_(True))
        completed = answered.where(Inquiry.awaiting_confirmation.is_not(True))
        count = visible.with_only_columns(
            func.count(Inquiry.id).filter(Inquiry.answer.is_(None)).label("open"),
            func.count(Inquiry.id)
            .filter(Inquiry.answer.is_not(None), Inquiry.awaiting_confirmation.is_(True))
            .label("waiting"),
            func.count(Inquiry.id)
            .filter(Inquiry.answer.is_not(None), Inquiry.awaiting_confirmation.is_not(True))
            .label("completed"),
        ).subquery()
        order = (Inquiry.answered_at.desc(), Inquiry.id.desc())
        pages = union_all(
            select(pending),
            select(waiting.order_by(*order).offset(awaiting_offset or 0).limit(21).subquery()),
            select(completed.order_by(*order).offset(completed_offset or 0).limit(21).subquery()),
        ).subquery()
        item = aliased(Inquiry, pages)
        snapshot = (
            select(count.c.open, count.c.waiting, count.c.completed, item)
            .select_from(count.outerjoin(pages, true()))
            .order_by(func.coalesce(item.answered_at, item.at).desc(), item.id.desc())
        )
        board = InquiryBoardLanes(unanswered=[], awaiting=[], completed=[], awaiting_count=0)
        for opened, waiting_count, completed_count, row in db.execute(snapshot):
            board.open_count = opened
            board.awaiting_count = waiting_count
            board.completed_count = completed_count
            if row is not None:
                lane = (
                    board.unanswered
                    if row.answer is None
                    else (board.awaiting if row.awaiting_confirmation else board.completed)
                )
                lane.append(result(row, actor))
        return board
    done = inquiry_page(actor, incoming, True, answered_offset).subquery()
    pages = union_all(select(pending), select(done)).subquery()
    ordered = select(pages).order_by(
        func.coalesce(pages.c.answered_at, pages.c.at).desc(), pages.c.id.desc()
    )
    rows = db.scalars(select(Inquiry).from_statement(ordered)).all()
    return InquiryBoard(
        unanswered=[result(row, actor) for row in rows if row.answer is None],
        answered=[result(row, actor) for row in rows if row.answer is not None],
    )


#: 問い合わせに回答する
@router.put(
    "/inquiries/{inquiry_id}/reply", responses=domain_errors(403, 404, 409), response_model=InquiryRecord
)
def reply_to_inquiry(
    #: 問い合わせの識別子
    inquiry_id: UUID,
    data: InquiryReply,
    request: Request,
    actor: User,
    db: DB,
):
    row = db.get(Inquiry, inquiry_id.hex)
    if row is None:
        raise HTTPException(404)
    request.state.target_subject_id = row.subject
    answer = data.answer.strip()
    if len(answer) < 2:
        raise HTTPException(422, "回答を入力してください")
    if row.answer is not None:
        if row.answer != answer:
            raise HTTPException(409, "すでに回答済みです")
        return result(row, actor)
    row.answer, row.answered_at = answer, now()
    row.awaiting_confirmation = True
    audit(db, actor, request, "inquiry.reply", "", row.id)
    db.commit()
    return result(row, actor)


#: 問い合わせ本人が回答を確認して完了する
@router.put(
    "/inquiries/{inquiry_id}/confirmation",
    responses=domain_errors(403, 404, 409),
    response_model=InquiryRecord,
    operation_id="confirmInquiry",
)
def confirm_inquiry(
    #: 問い合わせの識別子
    inquiry_id: UUID,
    request: Request,
    actor: User,
    db: DB,
):
    row = db.get(Inquiry, inquiry_id.hex)
    if row is None:
        raise HTTPException(404)
    if row.subject != actor.subject:
        raise HTTPException(403)
    if row.answer is None:
        raise HTTPException(409, "運営の回答を待ってください")
    if row.awaiting_confirmation:
        row.awaiting_confirmation = False
        audit(db, actor, request, "inquiry.confirm", "", row.id)
        db.commit()
    return result(row, actor)
