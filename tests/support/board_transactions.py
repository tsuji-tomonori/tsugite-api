"""業務状態と監査行を同じトランザクションで書き込む境界を検査する。"""

from contextlib import contextmanager

from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from tsugite_db.models import Event


@contextmanager
def fail_audit_commit(action):
    """業務データと監査行がDBへ送られた直後、確定前に書き込み競合を返す。"""

    def fail(db, _context):
        if any(isinstance(row, Event) and row.action == action for row in db.new):
            cause = RuntimeError("監査保存時の競合")
            cause.sqlstate = "40001"
            raise OperationalError("commit", {}, cause)

    event.listen(Session, "after_flush", fail)
    try:
        yield
    finally:
        event.remove(Session, "after_flush", fail)
