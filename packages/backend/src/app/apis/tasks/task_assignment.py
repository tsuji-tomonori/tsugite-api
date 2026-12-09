"""プロジェクト宛ての審査を、現在の段階を担当できる所属者に割り当てる。"""

import json

from app.apis.organization.directory import federated_members, roster
from app.core.catalog import event, record
from app.core.config import local_demo
from app.core.member_profiles import directory_profiles
from app.core.offers import can_review
from app.core.publication import reviewer
from app.core.task_assignment import access_tasks, publication_tasks
from app.core.workspace import units
from app.dependencies import DB, User
from app.outputs.members import NamedMember
from app.schemas.catalog.tasks import TaskAssignment, TaskKind, TaskStage
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Query, Request
from tsugite_db.models import Access, Asset

router = APIRouter()


def target(db, actor, kind, key, node, revision):
    if kind == "publication":
        row = asset = record(db, key)
        if not asset.publication_request or not reviewer(asset, actor):
            raise HTTPException(403)
        state = json.loads(asset.publication_request)
        stages = publication_tasks(asset.id, state, actor, asset.owner)
        applicant = state["applicant"]
    else:
        row = db.get(Access, key)
        if row is None:
            raise HTTPException(404)
        asset = record(db, row.asset_id)
        if row.status != "pending" or not can_review(db, actor, asset, row):
            raise HTTPException(403)
        state = row.application
        stages = access_tasks(row, actor, asset.owner)
        applicant = row.applicant
    if row.revision != revision:
        raise HTTPException(409, "審査段階が更新されました。再読み込みしてください")
    stage = next((s for s in stages if s["node"] == node and s["project"]), None)
    if stage is None:
        raise HTTPException(403)
    return row, asset, state, stage, applicant


def candidates(db, stage, applicant):
    project = stage["project"]
    _, known = roster(db, current_groups=not local_demo())
    members = [r for r in known if r["unit_id"] == project]
    members.extend(federated_members(db, units(db), project, members))
    leaders_only = stage["reviewer"] == "project_leader" or stage["reviewer"].startswith("unit/")
    eligible = [
        r
        for r in members
        if r["unit_id"] == project and r["subject"] != applicant and (not leaders_only or r["leader"])
    ]
    profiles = directory_profiles(db, (r["subject"] for r in eligible))
    return [
        dict(
            subject=r["subject"],
            username=r["username"],
            full_name=profiles[r["subject"]].full_name if r["subject"] in profiles else None,
        )
        for r in eligible
    ]


#: 審査段階の担当候補を取得する
@router.get(
    "/task-assignment",
    response_model=list[NamedMember],
    responses=domain_errors(403, 404, 409),
    operation_id="taskCandidates",
)
def task_candidates(
    actor: User,
    db: DB,
    #: 審査の種類
    kind: TaskKind,
    #: 申請の識別子
    key: str,
    #: 審査段階の番号
    node: int = Query(ge=0),
    #: 表示中の申請の版
    revision: int = Query(ge=1),
):
    _, _, _, stage, applicant = target(db, actor, kind, key, node, revision)
    return candidates(db, stage, applicant)


#: 審査段階のプロジェクト担当者を設定または解除する
@router.put(
    "/task-assignment",
    response_model=TaskStage,
    responses=domain_errors(403, 404, 409),
    operation_id="setTaskAssignee",
)
def set_task_assignee(data: TaskAssignment, request: Request, actor: User, db: DB):
    row, asset, state, stage, applicant = target(
        db, actor, data.kind, data.key, data.node, data.revision
    )
    assignments = state.setdefault("assignments", {})
    if not isinstance(assignments, dict):
        raise HTTPException(409, "審査の担当情報を読み込めません")
    key = str(data.node)
    if stage.get("subject") == data.subject:
        return TaskStage(**stage)
    if data.subject is None:
        assignments.pop(key, None)
    else:
        member = next(
            (m for m in candidates(db, stage, applicant) if m["subject"] == data.subject), None
        )
        if not member:
            raise HTTPException(422, "この段階を担当できるプロジェクトの所属者を選んでください")
        assignments[key] = dict(subject=data.subject, label=member["full_name"] or member["username"])
    encoded = json.dumps(state, ensure_ascii=False)
    if isinstance(row, Asset):
        row.publication_request = encoded
    else:
        row.submission = encoded
    event(
        db,
        request,
        actor,
        asset,
        "task.assign",
        stage["project"],
        detail=f"{data.kind} {data.key} 段階{data.node + 1} {data.subject or '未割当'}",
    )
    db.commit()
    return TaskStage(**{**stage, "subject": None, "label": "", **assignments.get(key, {})})
