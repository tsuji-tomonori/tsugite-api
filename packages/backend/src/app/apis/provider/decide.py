"""利用申請の承認と却下を受け付ける。"""

import json

from app.apis.organization.managed_grants import managed_grants
from app.core.catalog import NEXT, event, record, right_id
from app.core.offers import can_review
from app.core.publication import reviewable
from app.core.review_flow import pending_nodes, select_node
from app.core.task_assignment import require_assignee, review_id
from app.dependencies import DB, User
from app.schemas.catalog.access import Decision, Right
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from tsugite_db.models import Access, now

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
    previous, following = NEXT[data.action]
    if row.status != previous or row.revision != data.revision:
        raise HTTPException(409, "申請状態が変わりました。再読み込みしてください")
    audit_action = data.action
    task_id = None
    if row.stage and data.action in ("approve", "reject"):
        evidence = row.application
        node = None
        stage = row.stage
        if evidence.get("flow"):
            node = select_node(reviewable(evidence, actor, asset.owner), data.node)
            stage = evidence["flow"][node]["reviewer"]
            if data.action == "approve":
                evidence["completed"].append(node)
        index = node if node is not None else len(evidence["decisions"])
        task_id = review_id(row.id, evidence, index)
        require_assignee(evidence, index, actor)
        evidence["decisions"].append(
            {
                "at": now().isoformat(),
                "stage": stage,
                **({"node": node} if node is not None else {}),
                "actor": actor.subject,
                "reason": data.reason,
                "action": data.action,
            }
        )
        next_index = len(evidence["decisions"])
        if node is not None:
            ready = pending_nodes(evidence)
            next_stage = evidence["flow"][ready[0]]["reviewer"] if ready else None
        else:
            next_stage = evidence["steps"][next_index] if next_index < len(evidence["steps"]) else None
        if data.action == "approve" and next_stage:
            row.stage = next_stage
            following = "pending"
            audit_action = "step.approve"
        else:
            row.stage = None
        row.submission = json.dumps(evidence, ensure_ascii=False)
    else:
        if data.action in {"approve", "reject"}:
            task_id = review_id(row.id, row.application, 0)
            require_assignee(row.application, 0, actor)
        row.stage = None
    row.status = following
    row.decision_note = data.reason
    event(db, request, actor, asset, audit_action, project, environment, data.reason, event_id=task_id)
    db.commit()
    return row
