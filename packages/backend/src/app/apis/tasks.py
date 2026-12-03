"""共有キーで指定したタスクを、ボードと同じ閲覧範囲から取得する。"""

from app.apis.catalog.publish import visible_publications
from app.apis.catalog.requests import visible_requests
from app.apis.governance.notifications import personal_reviews
from app.apis.inquiries import result, visible_inquiries
from app.dependencies import DB, User
from app.schemas.catalog.access import Right
from app.schemas.catalog.listings import ReviewListing
from app.schemas.errors import domain_errors
from app.schemas.inquiries import InquiryRecord
from app.schemas.notifications import TaskReview
from fastapi import APIRouter, HTTPException
from tsugite_db.models import Event, Inquiry

router = APIRouter()


#: 共有キーから閲覧可能なタスクの詳細を取得する
@router.get(
    "/tasks/{task_key}",
    response_model=InquiryRecord | TaskReview | Right | ReviewListing,
    responses=domain_errors(404),
    operation_id="taskDetail",
)
def task_detail(
    #: 種別と段階固有の識別子を含むタスクキー
    task_key: str,
    actor: User,
    db: DB,
    #: 審査中のタスクの種類と申請識別子
    source: str = "",
):
    prefix, _, key = task_key.partition("-")
    if prefix == "INQ":
        inquiry = db.scalar(visible_inquiries(actor, actor.admin).where(Inquiry.id == key))
        if inquiry is not None:
            return result(inquiry, actor)
    if prefix == "REV":
        history = db.execute(personal_reviews(actor).where(Event.id == key)).mappings().one_or_none()
        if history is not None:
            return history
        kind, _, resource = source.partition("/")
        if kind == "access":
            rows = visible_requests(actor, db, True, key=resource)
        elif kind == "publication":
            rows = visible_publications(actor, db, resource)
        else:
            rows = []
        for row in rows:
            if any(stage.task_id == key for stage in row.tasks):
                return row
    raise HTTPException(404, "タスクが見つからないか、閲覧権限がありません。")
