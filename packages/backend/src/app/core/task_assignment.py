"""審査段階ごとの宛先と担当者を決定する。"""

from app.core.publication import reviewable
from fastapi import HTTPException


def task_stages(state, actor, owner, stage, index):
    if state.get("flow"):
        stages = [(i, state["flow"][i]["reviewer"]) for i in reviewable(state, actor, owner)]
    else:
        stages = [(index, stage or "provider")]
    tasks = []
    for node, reviewer in stages:
        project = ""
        if reviewer in {"provider", "project_leader"} and owner in actor.projects:
            project = owner
        elif reviewer.startswith(("member/", "unit/")) and reviewer.split("/", 1)[1] in actor.projects:
            project = reviewer.split("/", 1)[1]
        assignment = state.get("assignments", {}).get(str(node), {})
        tasks.append(dict(node=node, reviewer=reviewer, project=project, **assignment))
    return tasks


def access_tasks(grant, actor, owner):
    state = grant.application
    stage = grant.stage or ("provider" if owner in actor.projects else "department")
    return task_stages(state, actor, owner, stage, len(state.get("decisions", [])))


def publication_position(state):
    return len(state.get("steps", state["remaining"])) - len(state["remaining"])


def publication_tasks(state, actor, owner):
    return task_stages(state, actor, owner, state["remaining"][0], publication_position(state))


def require_assignee(state, node, actor):
    selected = state.get("assignments", {}).get(str(node))
    if selected and selected["subject"] != actor.subject:
        raise HTTPException(403, "この段階は別の担当者に割り当てられています")
