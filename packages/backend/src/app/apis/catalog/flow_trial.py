"""保存前の承認経路に試行条件を当てはめて、段階と担当候補を返す。"""

from collections import defaultdict

from app.apis.governance.directory import federated_members, roster, workspace
from app.apis.governance.members import portal_admins
from app.core.auth import Actor
from app.core.config import local_demo
from app.core.publication import assigned, validate_flow
from app.core.review_flow import initial_state, node_states
from app.core.workspace import ancestry, units
from app.dependencies import DB, User
from app.outputs.preflight import TrialStage
from app.schemas.catalog.publication import FlowTrial
from app.schemas.errors import domain_errors
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException

router = APIRouter()


#: 未保存の承認フローを実際の段階・担当判定で試行する
@router.post(
    "/review-flow-trial",
    response_model=list[TrialStage],
    responses=domain_errors(403, 503),
    operation_id="trialReviewFlow",
)
def trial_review_flow(data: FlowTrial, actor: User, db: DB):
    if (data.publication and not actor.admin) or (
        not data.publication and data.owner not in actor.owners
    ):
        raise HTTPException(403)
    directory = workspace(actor, db)
    people = {u["subject"]: u.get("full_name") or u["username"] for u in directory["users"]}
    people.setdefault(actor.subject, actor.subject)
    visible = {u["id"]: u["kind"] for u in directory["units"]}
    if (
        data.applicant not in people
        or visible.get(data.owner) != "project"
        or visible.get(data.project) != "project"
        or data.department
        and visible.get(data.department) != "department"
    ):
        raise HTTPException(422, "閲覧できる申請者・所属を選んでください")
    validate_flow(db, data.flow)
    tree = units(db)
    departments = ancestry(tree, [data.department])
    flow = [n.model_dump() for n in data.flow]
    state = initial_state(
        flow, {data.environment}, data.owner if data.publication else data.project, departments
    )
    accounts, rows = roster(db, current_groups=not local_demo())
    admins = portal_admins(db) if any(n.reviewer == "admin" for n in data.flow) else set()
    try:
        rows.extend(federated_members(db, tree, None, rows))
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(503, "承認候補の所属を確認できませんでした") from exc
    projects, leads = defaultdict(set), defaultdict(set)
    for row in rows:
        subject, unit = row["subject"], row["unit_id"]
        if tree.get(unit, {}).get("kind") == "project":
            projects[subject].add(unit)
        if row["leader"]:
            leads[subject].add(unit)
    subjects = (
        set(accounts)
        | set(projects)
        | admins
        | {n.reviewer[7:] for n in data.flow if n.reviewer.startswith("person/")}
    )
    candidates = [
        Actor(
            s,
            frozenset(projects[s]),
            frozenset(projects[s]),
            False,
            False,
            admin=s in admins,
            leads=frozenset(leads[s]),
        )
        for s in sorted(subjects)
        if s != data.applicant
    ]
    result = []
    for node, status in zip(data.flow, node_states(state), strict=True):
        eligible = [
            c.subject
            for c in candidates
            if status != "skipped" and assigned(node.reviewer, c, data.owner, departments)
        ]
        result.append(
            dict(
                state=status,
                recipients=[people[s] for s in eligible if s in people],
                undisclosed=sum(s not in people for s in eligible),
            )
        )
    return result
