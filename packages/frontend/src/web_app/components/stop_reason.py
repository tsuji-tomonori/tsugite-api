"""停止理由の入力と、対象を管理・監査できる人向けの表示を組み立てる。"""

from actions.stop_reason import read_stop_reason, selection
from content.input_rules import input_rule
from puepy import t
from runtime.portal_ui import ctx

from components.controls import btn, field


def stop_reason_field() -> None:
    """確定時だけ保存する停止理由の入力欄を置く。"""
    field("停止理由", "stop-reason", textarea=True, required=input_rule("stop-reason"))
    t.p("理由はこの対象を管理・監査できる人だけが確認できます。通知には載りません。")


def stop_reason_reference(kind: str, key: str, request_id: str = "") -> None:
    """現在の対象に対応した専用ボタンと、許可済みの応答だけを表示する。"""
    btn("記録した停止理由を確認", read_stop_reason, kind, key, request_id, intent="view")
    shown = ctx.get("stop_reason_result")
    if shown and shown[0] == selection(kind, key, request_id):
        label = "停止理由" if request_id else "直近の停止理由"
        t.p(label + "：" + (shown[1] or "記録なし"), role="status")
