"""現行版が監査保存の障害を元の要求へ結び付けて記録することを検証する。"""

import pytest
from api_auth import authorizer
from fastapi import HTTPException


def test_denial_audit_failure_reports_storage_error(incoming, policy):
    """拒否記録の保存が失敗した場合はDB例外と要求IDを保ったまま通知する。"""
    db, _, _ = policy
    authorizer.check_operation.side_effect = HTTPException(403)
    failure = OSError("storage")
    db.commit.side_effect = failure
    with pytest.raises(OSError, match="storage") as raised:
        authorizer.handler(incoming, None)
    fields = authorizer.emit.call_args.kwargs
    assert raised.value is fields["exception"] is failure
    assert (fields["reason"], fields["request_id"], fields["failed"]) == ("OSError", "req", True)
