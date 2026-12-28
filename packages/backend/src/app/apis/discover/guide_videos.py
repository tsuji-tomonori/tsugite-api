"""本人が現在の役割で閲覧できる操作動画と、その再生位置を返す。"""

import base64

from app.core.workspace import workspace_targets
from app.dependencies import DB, User
from app.integrations.guide_videos import PART_SIZE, UNAVAILABLE, current, read
from app.schemas.errors import domain_errors
from app.schemas.guide_videos import GuideLibrary, GuideMovie, GuideVideoPart
from fastapi import APIRouter, HTTPException, Path, Query

router = APIRouter()


def visible(db, actor, data: dict) -> dict[str, str]:
    """提供先の有無は業務メニューと同じ条件で判定し、兼務時も映像内の全役割を要求する。"""
    roles = {"consumer"}
    if any(target.owner in actor.owners for target in workspace_targets(db).values()):
        roles.add("provider")
    if actor.leads:
        roles.add("leader")
    if actor.auditor:
        roles.add("auditor")
    if actor.admin:
        roles.add("admin")
    available = {}
    for filename, video in data["videos"].items():
        name = video["edition"]
        if not video["roles"] or not set(video["roles"]) <= roles:
            continue
        if name not in available or filename == name:
            available[name] = filename
    return available


#: 本人が見られる操作動画と再生位置を取得する
@router.get(
    "/guide-videos",
    operation_id="guideVideos",
    response_model=GuideLibrary,
    responses=domain_errors(401, 404, 503),
)
def guide_videos(
    actor: User,
    db: DB,
    #: 操作中の画面を配備したコミット
    revision: str = Query(pattern="^[0-9a-f]{40}$"),
):
    _, data = current(revision)
    points = {p["id"]: (n, p) for n, rows in data["cuts"].items() for p in rows}
    movies = []
    for edition, filename in visible(db, actor, data).items():
        video = data["videos"][filename]
        file = data["files"][filename + ".mp4"]
        cues = []
        for step, start in video["steps"].items():
            chapter, point = points[step]
            cues.append(
                dict(
                    step=step,
                    chapter=chapter,
                    route=point["route"],
                    start_ms=start,
                    caption=point["text"],
                )
            )
        movies.append(
            GuideMovie(
                edition=edition,
                duration_ms=video["duration_ms"],
                parts=(file["bytes"] + PART_SIZE - 1) // PART_SIZE,
                sha256=file["sha256"],
                cues=cues,
            )
        )
    return {"revision": revision, "generation": data["run"], "movies": movies}


#: 配備済みの操作動画から本人の役割で視聴できる部分を取得する
@router.get(
    "/guide-videos/{edition}",
    operation_id="guideVideoPart",
    response_model=GuideVideoPart,
    responses=domain_errors(401, 404, 503),
)
def guide_video_part(
    actor: User,
    db: DB,
    #: 短編の番号または通し版の識別子
    edition: str = Path(pattern="^(0[1-9]|1[0-9]|20|consumer|provider|leader|auditor|admin|all)$"),
    #: 操作中の画面を配備したコミット
    revision: str = Query(pattern="^[0-9a-f]{40}$"),
    #: 索引を取得した実行の識別子
    generation: str = Query(pattern="^[0-9a-f]{32}$"),
    #: 先頭を0とする分割番号
    part: int = Query(ge=0, le=1023),
):
    bucket, data = current(revision, generation)
    filename = visible(db, actor, data).get(edition)
    if not filename:
        raise HTTPException(403, "この業務の動画を視聴する権限がありません")
    name = filename + ".mp4"
    start = part * PART_SIZE
    size = min(PART_SIZE, data["files"][name]["bytes"] - start)
    if size <= 0:
        raise HTTPException(404, UNAVAILABLE)
    contents = read(bucket, f"guide/{revision}/{generation}/{name}", start, size)
    return {"part": part, "content": base64.b64encode(contents).decode("ascii")}
