"""利用申請の承認と却下を受け付ける。"""

from app.apis.organization.managed_grants import managed_grants
from app.core.catalog import event, record, right_id
from app.core.grant_decisions import decide_grant
from app.core.offers import can_review
from app.dependencies import DB, User
from app.schemas.catalog.access import Decision, Right
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from tsugite_db.models import Access

router = APIRouter()


#: 個人の利用申請を承認・却下・取り下げ・取消する
@router.post(
    "/requests/{key}/{project}/{environment}/{principal}",
    responses=domain_errors(403, 404, 409, 503),
    response_model=Right,
    operation_id="decidePersonal",
)
#: プロジェクトの利用申請を承認・却下・取り下げ・取消する
@router.post(
    "/requests/{key}/{project}/{environment}",
    responses=domain_errors(403, 404, 409),
    response_model=Right,
    operation_id="decide",
)
def decide(
    #: 申請対象APIの識別子
    key: str,
    #: 利用プロジェクトの識別子
    project: str,
    #: 提供環境
    environment: str,
    data: Decision,
    request: Request,
    actor: User,
    db: DB,
    #: 申請一覧が返した個人申請IDの末尾の識別子
    principal: str = "",
):
    asset = record(db, key)
    row = db.get(Access, right_id(key, project, environment) + ("/" + principal if principal else ""))
    if row is None:
        raise HTTPException(404)
    request.state.target_subject_id = row.subject or row.applicant
    if data.action == "withdraw":
        allowed = row.subject == actor.subject if row.subject else project in actor.projects
    elif data.action == "revoke":
        allowed = (
            db.scalar(managed_grants(db, actor, grant=row, owner=asset.owner).where(Access.id == row.id))
            is not None
        )
    else:
        allowed = can_review(db, actor, asset, row)
    if not allowed:
        raise HTTPException(403)
    audit_action, task_id = decide_grant(row, asset, actor, data)
    if audit_action == "approve" and row.status == "approved":
        row.approval_basis = "manual"
        row.approval_request_id = request.state.request_id
        row.approval_revision = row.revision + 1
    snapshot = None
    if audit_action == "step.approve":
        snapshot = {
            "review_applicant": row.applicant,
            "review_purpose": row.reason,
            "review_scope": "personal" if row.subject else "project",
            "review_next_stage": row.stage,
        }
    event(
        db,
        request,
        actor,
        asset,
        audit_action,
        project,
        environment,
        data.reason,
        event_id=task_id,
        review_snapshot=snapshot,
    )
    db.commit()
    return row
