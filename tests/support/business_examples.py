"""業務例の期待は実装・Quint・再生のいずれにも依存させず、入力と判定時点を固定する。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Outcome:
    http: int
    stored: str
    changed: int
    forwarded: int = 0


# changed は業務表の変更行数。追記型の監査と呼出履歴は別の観測にする。
HANDOVER = (
    ("first-first-remove", Outcome(409, "first", 0)),
    ("second-second-add", Outcome(403, "first", 0)),
    ("first-second-add", Outcome(200, "first second", 1)),
    ("first-second-add", Outcome(200, "first second", 0)),
    ("second-first-remove", Outcome(200, "second", 1)),
    ("first-second-remove", Outcome(403, "second", 0)),
    ("second-second-remove", Outcome(409, "second", 0)),
)
INTERRUPTED = (
    ("apply", Outcome(201, "pending", 1)),
    ("approve", Outcome(200, "approved", 1)),
    ("revokeBeforeForward", Outcome(403, "revoked", 1)),
)
CONTROLS = (
    ("apply", Outcome(201, "pending", 1)),
    ("invoke", Outcome(403, "pending", 0)),
    ("approve", Outcome(200, "approved", 1)),
    ("invoke", Outcome(200, "approved", 0, 1)),
    ("unpublish", Outcome(200, "approved", 0)),
    ("invoke", Outcome(200, "approved", 0, 1)),
    ("revoke", Outcome(200, "revoked", 1)),
    ("invoke", Outcome(403, "revoked", 0)),
)


def reference(operations):
    """申請を作成してから判断する。承認前の取消や、途中停止の前提がない列は再生しない。"""
    status = "absent"
    outcomes = []
    for operation in operations:
        if operation == "apply" and status == "absent":
            result = Outcome(201, "pending", 1)
        elif operation == "approve" and status == "pending":
            result = Outcome(200, "approved", 1)
        elif operation == "revokeBeforeForward" and status == "approved":
            result = Outcome(403, "revoked", 1)
        elif operation == "invoke":
            result = Outcome(200, status, 0, 1) if status == "approved" else Outcome(403, status, 0)
        elif operation == "revoke" and status == "approved":
            result = Outcome(200, "revoked", 1)
        elif operation == "unpublish":
            result = Outcome(200, status, 0)
        else:
            raise ValueError((status, operation))
        outcomes.append(result)
        status = result.stored
    return tuple(outcomes)
