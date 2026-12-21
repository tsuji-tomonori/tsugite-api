"""利用権の申請・審査・提供終了時の状態遷移を判定する。"""

import json

from app.core.catalog import NEXT
from app.core.publication import reviewable
from app.core.review_flow import pending_nodes, select_node
from app.core.task_assignment import require_assignee, review_id
from app.core.workspace import policy
from fastapi import HTTPException
from tsugite_db.models import now


def initialize_grant(grant, asset, actor, data, route):
    grant.status = "pending"
    grant.approval_basis = grant.approval_request_id = grant.approval_revision = None
    grant.subject = actor.subject if data.personal else None
    grant.applicant = actor.subject
    grant.decision_note = None
    grant.reason = data.reason
    rules = policy(asset)
    if (
        route == "auto"
        or route == "legacy"
        and (
            actor.departments.intersection(rules.get("auto_departments", []))
            or actor.titles.intersection(rules.get("auto_titles", []))
        )
    ):
        grant.status = "approved"
        grant.approval_basis = "automatic"
        grant.approval_revision = (grant.revision or 0) + 1
        note = "提供者の自動承認条件に一致"
        grant.decision_note = note
        return note
    return None


def decide_grant(row, asset, actor, data):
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
    return audit_action, task_id


def close_grant(right, reason):
    right.stage = None
    action = "revoke" if right.status == "approved" else "reject"
    right.decision_note = reason
    right.status = "revoked" if action == "revoke" else "rejected"
    return action
