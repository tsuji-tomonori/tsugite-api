"""提出時の分岐を確定し、依存する段階の全承認を待って次の担当を開く。"""

from fastapi import HTTPException


def initial_state(nodes, environment, project, departments):
    attributes = {"environment": environment, "project": {project}, "department": departments}
    skipped = []
    for index, node in enumerate(nodes):
        condition = node.get("when")
        if condition and (
            (condition["value"] in attributes[condition["field"]]) != condition["matches"]
        ):
            skipped.append(index)
    return {"flow": nodes, "skipped": skipped, "completed": []}


def start_flow(nodes, environment, project, departments):
    state = initial_state(nodes, environment, project, departments)
    if len(state["skipped"]) == len(nodes):
        raise HTTPException(422, "この申請に該当する承認段階がありません")
    return state


def node_states(state):
    passed = set()
    statuses = []
    for index, node in enumerate(state["flow"]):
        ready = passed.issuperset(node["after"])
        if index in state["completed"]:
            status = "approved"
            passed.add(index)
        elif index in state["skipped"]:
            status = "skipped"
            if ready:
                passed.add(index)
        else:
            status = "ready" if ready else "waiting"
        statuses.append(status)
    return statuses


def pending_nodes(state):
    return [index for index, status in enumerate(node_states(state)) if status == "ready"]


def select_node(eligible, selected):
    if selected is None and len(eligible) == 1:
        return eligible[0]
    if selected is None and eligible:
        raise HTTPException(422, "判断する承認段階を選んでください")
    if selected not in eligible:
        raise HTTPException(403, "この段階を判断できません")
    return selected
