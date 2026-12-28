"""本人に表示する動画の入口と、取得済み索引にある該当場面を選ぶ。"""

from typing import Any

from content.guide_workflows import ROLES, WORKFLOWS

CHAPTERS = {
    identity: f"{n:02}" for n, workflow in enumerate(WORKFLOWS, 1) for identity, _ in workflow.points
}
TITLES = {
    **{f"{n:02}": f"第{n:02}編　{w.title}" for n, w in enumerate(WORKFLOWS, 1)},
    **{actor: label + "の通し版" for actor, label in ROLES.items()},
    "all": "全20編の通し版",
}


def eligible(user: dict[str, Any], edition: str) -> bool:
    """画面の入口を絞る。映像の配信可否は取得のたびにサーバーで確定する。"""
    roles = {
        "consumer": True,
        "provider": bool(user.get("targets")),
        "leader": bool(user.get("leads")),
        "auditor": bool(user.get("auditor")),
        "admin": bool(user.get("admin")),
    }
    if edition == "all":
        return all(roles.values())
    return roles[WORKFLOWS[int(edition) - 1].role if edition.isdigit() else edition]


def matches(
    movies: list[dict[str, Any]], edition: str, step: str, route: str
) -> list[tuple[dict[str, Any], int]]:
    """指定された手順か画面に一致する最初の位置を各短編から引く。通し版は明示的に選ぶ。"""
    found = []
    for movie in movies:
        name = movie["edition"]
        if edition:
            if name != edition:
                continue
        elif not name.isdigit():
            continue
        for cue in movie["cues"]:
            if (step and cue["step"] != step) or (route and cue["route"] != route):
                continue
            found.append((movie, cue["start_ms"]))
            break
    return found
