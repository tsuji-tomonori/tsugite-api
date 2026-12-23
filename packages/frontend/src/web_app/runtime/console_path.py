"""仕様から移った同じ利用文脈だけへ、一度限りパス入力を渡す。"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ConsolePathHandoff:
    """セッション内の一時値。URL・履歴・認証情報には含めない。"""

    subject: str
    asset: str
    revision: int
    operation: str
    environment: str
    project: str
    params: dict[str, str]


def create_path_handoff(
    subject: str | None,
    asset: dict[str, Any],
    operation: str,
    env: str,
    project: str,
    entered_paths: dict[str, str],
) -> ConsolePathHandoff | None:
    """現在の公開仕様と空でないパス入力を対象にする。"""
    revision = asset.get("revision")
    asset_id = asset.get("id")
    inputs = {"path:" + name: value for name, value in entered_paths.items() if value}
    if (
        not subject
        or not isinstance(asset_id, str)
        or not isinstance(revision, int)
        or isinstance(revision, bool)
        or not inputs
    ):
        return None
    return ConsolePathHandoff(subject, asset_id, revision, operation, env, project, inputs)


def clear_path_handoff(state: dict[str, Any]) -> None:
    """別の読み込みやログイン失効では、この導線の一時入力だけを捨てる。"""
    state.pop("console_path_pending", None)
    if (state.get("console_draft") or {}).get("from_specification"):
        state.pop("console_draft", None)


def apply_path_handoff(state: dict[str, Any], handoff: ConsolePathHandoff, page: str) -> None:
    """現在の承認済みの商品・版・操作・利用条件・利用者がそろった場合だけ表示へ渡す。"""
    asset = state.get("console_asset") or {}
    selection = state.get("console_context") or {}
    allowed = asset.get("allowed_operations")
    if (
        state.get("console_path_pending") is not handoff
        or page != "console/" + handoff.asset
        or state.get("console_mode") != "approved"
        or state.get("console_draft")
        or (state.get("me") or {}).get("subject") != handoff.subject
        or asset.get("id") != handoff.asset
        or asset.get("revision") != handoff.revision
        or asset.get("suspended")
        or handoff.environment not in asset.get("environments", ())
        or selection.get("operation") != handoff.operation
        or selection.get("env") != handoff.environment
        or selection.get("project") != handoff.project
        or (allowed is not None and handoff.operation not in allowed)
    ):
        return
    if not any(
        grant.get("asset_id") == handoff.asset
        and grant.get("environment") == handoff.environment
        and grant.get("project") == handoff.project
        and grant.get("status") == "approved"
        and grant.get("subject") in (None, "", handoff.subject)
        for grant in state.get("console_rights", ())
    ):
        return
    state["console_draft"] = {"params": dict(handoff.params), "from_specification": True}
