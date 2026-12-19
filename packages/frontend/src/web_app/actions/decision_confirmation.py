"""確定前に表示した対象と影響を確認し、監査に残す理由を読み取る。"""

from apis import client
from js import window
from runtime.portal_ui import ctx


def confirmed_reason(message: str, reason: str, field: str) -> str | None:
    """確定時に入力された理由を返し、取消時は元のフォームを保つ。"""
    answer = window.prompt(message + "\n記録する理由を確認してください。", reason)
    if answer is None:
        ctx["keep_form"] = True
        return None
    final = str(answer).strip()
    if not final:
        raise client.FieldError({field: "理由を入力してください。"})
    return final


def confirmed_approval(kind: str, title: str, node: int | None, reason: str) -> bool:
    """対象、段階、理由を承認前に示し、取消時は元の入力を保つ。"""
    stage = f"第{node + 1}段階" if node is not None else "現在の段階"
    if window.confirm(f"{kind}：{title}\n{stage}を承認しますか？\n判断理由：{reason}"):
        return True
    ctx["keep_form"] = True
    return False
