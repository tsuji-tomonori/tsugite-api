"""公開版の移行予定を利用者に知らせる。"""

import json

from app.core.catalog import event, record
from app.core.diagnostics import asset_object
from app.core.workspace import private_project
from app.dependencies import DB, User
from app.schemas.catalog.fields import Env
from app.schemas.catalog.versions import Retirement, RetirementChange
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from tsugite_db.models import Access, AssetRoute, Notice, now

router = APIRouter()


#: 同一商品の新版を指定し、環境別の提供終了を予約する
@router.put(
    "/apis/{key}/version-retirement/{environment}",
    response_model=Retirement,
    responses=domain_errors(403, 404, 409),
)
def schedule_retirement(
    #: 旧版の商品識別子
    key: str,
    #: 提供を終了する環境
    environment: Env,
    data: RetirementChange,
    request: Request,
    actor: User,
    db: DB,
):
    old = record(db, key)
    target_id = db.scalar(select(AssetRoute.asset_id).where(AssetRoute.slug == data.successor))
    new = record(db, target_id or data.successor)
    if old.owner != new.owner or old.owner not in actor.owners:
        raise HTTPException(403, "同じ提供プロジェクトの版を選んでください")
    if (
        old.revision != data.revision
        or not old.version_root
        or old.version_root != new.version_root
        or old.id == new.id
        or not new.published
        or new.suspended
        or environment not in asset_object(old, "targets")
        or environment not in asset_object(new, "targets")
        or environment in json.loads(new.retirements or "{}")
    ):
        raise HTTPException(409, "公開中の移行先・環境と現在の設定を確認してください")
    windows = json.loads(old.retirements or "{}")
    if environment in windows or data.ends_at <= now():
        raise HTTPException(409, "終了予定のない環境と未来の日時を指定してください")
    window = Retirement(successor=new.id, ends_at=data.ends_at)
    windows[environment] = window.model_dump(mode="json")
    old.retirements = json.dumps(windows)
    grants = db.execute(
        select(Access.project, Access.subject).where(
            Access.asset_id == old.id, Access.environment == environment, Access.status == "approved"
        )
    )
    for project in sorted(
        {private_project(subject) if subject else project for project, subject in grants}
    ):
        db.add(
            Notice(
                sender=actor.subject,
                project=project,
                asset_id=old.id,
                title=(old.name + "の版移行")[:160],
                body=f"{environment} の現行版は {data.ends_at.isoformat()} に終了します。移行先は {new.name} です。商品詳細から新版の利用を申請してください。",
            )
        )
    event(
        db,
        request,
        actor,
        old,
        "version.retirement",
        environment=environment,
        detail=new.id + " " + data.ends_at.isoformat(),
    )
    db.commit()
    return window
