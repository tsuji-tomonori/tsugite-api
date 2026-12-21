"""呼び出し主体と、呼び出し時に記録した組織の帰属から閲覧範囲を求める。"""

from app.core.workspace import private_project
from sqlalchemy import or_, select, true
from tsugite_db.models import AccessLog, Event, LogUnit


def business_audit_scope(actor):
    """業務監査を現在の管理者・監査担当または既存の提供先・利用先の範囲に絞る。"""
    if actor.auditor or actor.admin:
        return true()
    return or_(
        Event.owner.in_(actor.owners),
        Event.project.in_(actor.projects | {private_project(actor.subject)}),
    )


def led_calls(tree, leads):
    projects = [key for key in leads if tree.get(key, {}).get("kind") == "project"]
    departments = [key for key in leads if tree.get(key, {}).get("kind") == "department"]
    return or_(
        AccessLog.project.in_(projects),
        AccessLog.request_id.in_(select(LogUnit.request_id).where(LogUnit.unit_id.in_(departments))),
    )
