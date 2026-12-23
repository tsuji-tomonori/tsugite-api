"""提供元へ明示共有した受付だけを、現在有効な担当者に振り分ける。"""

from typing import Literal
from uuid import UUID

from app.apis.organization.directory import audit
from app.apis.organization.unit_summaries import IncompleteDirectory, external_groups, external_subjects
from app.core.auth import DEMO_GROUPS
from app.core.config import local_demo, settings
from app.core.member_profiles import directory_profiles, excluded_directory_members
from app.core.workspace import allowed_audience, project_ids
from app.dependencies import DB, User
from app.schemas.errors import domain_errors
from app.schemas.provider_inquiries import (
    ProviderInquiryAssignment,
    ProviderInquiryCandidate,
    ProviderInquiryDetail,
    ProviderInquiryReply,
    ProviderInquirySubmission,
    ProviderInquirySummary,
)
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from tsugite_db.models import Affiliation, Asset, ProviderInquiry, now

router = APIRouter()


def current_asset(db, row):
    asset = db.get(Asset, row.asset_id)
    return asset is not None and asset.removed_at is None and asset.owner == row.owner


def live_provider_subjects(db, owner):
    """現在の提供者グループを既存の名簿参照権限で読み、所属解除済みは許さない。"""
    if local_demo():
        candidates = {
            subject
            for subject, groups in DEMO_GROUPS.items()
            if owner in project_ids(db, [group[4:] for group in groups if group.startswith("own-")])
        }
        deleted, _ = excluded_directory_members(db, [(subject, owner) for subject in candidates])
        return {
            subject
            for subject in candidates - deleted
            if (affiliation := db.get(Affiliation, (subject, owner))) is None or affiliation.active
        }
    pool = settings().get("pool_id")
    if not pool:
        raise HTTPException(503, "現在の提供元の所属を確認できません")
    prior = external_groups(db, [owner])[owner]
    if not prior:
        return set()
    try:
        return external_subjects(
            db,
            pool,
            owner,
            prior,
            prefixes=("own-",),
            include_active_affiliations=True,
        )
    except IncompleteDirectory, ClientError, BotoCoreError:
        raise HTTPException(503, "現在の提供元の所属を確認できません") from None


def assigned(db, row, actor):
    return (
        row.assignee == actor.subject
        and row.owner in actor.owners
        and current_asset(db, row)
        and actor.subject in live_provider_subjects(db, row.owner)
    )


def summary(row, *, triage=False):
    state = (
        "完了"
        if row.confirmed
        else "利用者確認待ち"
        if row.answer
        else "回答待ち"
        if row.assignee
        else "未割当"
    )
    return ProviderInquirySummary(
        inquiry_id=row.id,
        asset_id=row.asset_id,
        asset_name=row.asset_name,
        title=None if triage else row.title,
        status=state,
        revision=row.revision,
    )


def detail(row, actor):
    return ProviderInquiryDetail(
        **summary(row).model_dump(),
        question=row.question,
        answer=row.answer,
        own=row.requester == actor.subject,
    )


def find(db, key):
    row = db.get(ProviderInquiry, key.hex)
    if row is None:
        raise HTTPException(404)
    return row


def commit_revision(db, row, revision):
    if row.revision != revision:
        raise HTTPException(409, "受付が更新されました。読み直してください")
    try:
        db.commit()
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, "受付が更新されました。読み直してください") from None


#: 指定の公開商品の提供元へ問い合わせを送る
@router.post(
    "/provider-inquiries",
    response_model=ProviderInquiryDetail,
    status_code=201,
    responses=domain_errors(404, 409),
)
def submit_provider_inquiry(data: ProviderInquirySubmission, actor: User, db: DB):
    question = data.question.strip()
    if len(question) < 2 or not data.title:
        raise HTTPException(422, "件名と問い合わせ内容を入力してください")
    asset = db.get(Asset, data.asset_id)
    if (
        asset is None
        or asset.removed_at is not None
        or not asset.published
        or not allowed_audience(asset, actor)
    ):
        raise HTTPException(404, "共有できる提供先がありません")
    key = data.inquiry_id.hex
    row = db.get(ProviderInquiry, key)
    if row is None:
        row = ProviderInquiry(
            id=key,
            requester=actor.subject,
            asset_id=asset.id,
            owner=asset.owner,
            asset_name=asset.name,
            title=data.title,
            question=question,
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            row = db.get(ProviderInquiry, key)
    if row is None or (row.requester, row.asset_id, row.owner, row.title, row.question) != (
        actor.subject,
        asset.id,
        asset.owner,
        data.title,
        question,
    ):
        raise HTTPException(409, "問い合わせ内容を確認してください")
    return detail(row, actor)


#: 本人の受付・担当分・管理者の割当対象を区別して一覧にする
@router.get(
    "/provider-inquiries", response_model=list[ProviderInquirySummary], responses=domain_errors(403, 503)
)
def list_provider_inquiries(
    actor: User,
    db: DB,
    #: 本人・割当担当・運営の一覧種別
    scope: Literal["mine", "assigned", "triage"] = "mine",
    #: 一覧で読み飛ばす件数
    offset: int = Query(0, ge=0),
):
    selection = select(ProviderInquiry)
    if scope == "mine":
        selection = selection.where(ProviderInquiry.requester == actor.subject)
    elif scope == "assigned":
        owners = {owner for owner in actor.owners if actor.subject in live_provider_subjects(db, owner)}
        selection = selection.join(Asset, Asset.id == ProviderInquiry.asset_id).where(
            ProviderInquiry.assignee == actor.subject,
            ProviderInquiry.owner.in_(owners),
            Asset.removed_at.is_(None),
            Asset.owner == ProviderInquiry.owner,
        )
    elif not actor.admin:
        raise HTTPException(403)
    rows = db.scalars(
        selection.order_by(ProviderInquiry.at.desc(), ProviderInquiry.id.desc()).offset(offset).limit(21)
    )
    return [summary(row, triage=scope == "triage") for row in rows]


#: 本人または現在の担当者が受付を開く
@router.get(
    "/provider-inquiries/{inquiry_id}",
    response_model=ProviderInquiryDetail,
    responses=domain_errors(404, 503),
)
def provider_inquiry(
    #: 対象の問い合わせ受付番号
    inquiry_id: UUID,
    actor: User,
    db: DB,
):
    row = find(db, inquiry_id)
    if row.requester != actor.subject and not assigned(db, row, actor):
        raise HTTPException(404)
    return detail(row, actor)


#: 管理者が当該提供プロジェクトの現在の候補だけを確認する
@router.get(
    "/provider-inquiries/{inquiry_id}/assignment",
    response_model=list[ProviderInquiryCandidate],
    responses=domain_errors(403, 404, 503),
)
def provider_inquiry_candidates(
    #: 対象の問い合わせ受付番号
    inquiry_id: UUID,
    actor: User,
    db: DB,
):
    if not actor.admin:
        raise HTTPException(403)
    row = find(db, inquiry_id)
    if not current_asset(db, row):
        raise HTTPException(404)
    candidates = live_provider_subjects(db, row.owner)
    candidates.discard(row.requester)
    profiles = directory_profiles(db, candidates)
    return [
        ProviderInquiryCandidate(
            subject=subject,
            label=(profiles[subject].display_name or profiles[subject].full_name or "氏名未登録")
            if subject in profiles
            else "氏名未登録",
        )
        for subject in sorted(candidates)
    ]


#: 管理者が提供元への問い合わせの担当を設定または解除する
@router.put(
    "/provider-inquiries/{inquiry_id}/assignment",
    response_model=ProviderInquirySummary,
    responses=domain_errors(403, 404, 409, 503),
)
def set_provider_inquiry_assignment(
    #: 対象の問い合わせ受付番号
    inquiry_id: UUID,
    data: ProviderInquiryAssignment,
    request: Request,
    actor: User,
    db: DB,
):
    if not actor.admin:
        raise HTTPException(403)
    row = find(db, inquiry_id)
    if data.assignee is not None and (
        data.assignee == row.requester
        or data.assignee not in live_provider_subjects(db, row.owner)
        or not current_asset(db, row)
        or row.answer is not None
    ):
        raise HTTPException(422, "現在の提供元で担当できる利用者を選んでください")
    if row.assignee != data.assignee:
        row.assignee = data.assignee
        audit(db, actor, request, "provider_inquiry.assignment", row.owner, row.id)
    commit_revision(db, row, data.revision)
    return summary(row, triage=True)


#: 現在の割当担当者が同じ受付へ回答する
@router.put(
    "/provider-inquiries/{inquiry_id}/reply",
    response_model=ProviderInquiryDetail,
    responses=domain_errors(404, 409, 503),
)
def reply_to_provider_inquiry(
    #: 対象の問い合わせ受付番号
    inquiry_id: UUID,
    data: ProviderInquiryReply,
    request: Request,
    actor: User,
    db: DB,
):
    row = find(db, inquiry_id)
    if not assigned(db, row, actor):
        raise HTTPException(404)
    answer = data.answer.strip()
    if len(answer) < 2:
        raise HTTPException(422, "回答を入力してください")
    if row.answer is not None and row.answer != answer:
        raise HTTPException(409, "すでに回答済みです")
    if row.answer is None:
        row.answer, row.answered_at = answer, now()
        audit(db, actor, request, "provider_inquiry.reply", row.owner, row.id)
    commit_revision(db, row, data.revision)
    return detail(row, actor)


#: 提供元への問い合わせを送信した本人が回答を確認する
@router.put(
    "/provider-inquiries/{inquiry_id}/confirmation",
    response_model=ProviderInquiryDetail,
    responses=domain_errors(404, 409),
)
def confirm_provider_inquiry(
    #: 対象の問い合わせ受付番号
    inquiry_id: UUID,
    request: Request,
    actor: User,
    db: DB,
    #: 同時確定の照合に使う受付版
    revision: int = Query(ge=1),
):
    row = find(db, inquiry_id)
    if row.requester != actor.subject:
        raise HTTPException(404)
    if row.answer is None:
        raise HTTPException(409, "提供元の回答を待ってください")
    if not row.confirmed:
        row.confirmed = True
        audit(db, actor, request, "provider_inquiry.confirm", row.owner, row.id)
    commit_revision(db, row, revision)
    return detail(row, actor)
