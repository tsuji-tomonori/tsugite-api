"""ロール・環境・操作の日本語表示名を定義する。"""

from dataclasses import dataclass

LABEL = {
    "pending": "承認待ち",
    "approved": "利用中",
    "rejected": "却下",
    "revoked": "取消済み",
    "withdrawn": "取下げ済み",
    "sandbox": "検証",
    "staging": "準本番",
    "production": "本番",
}


ACTIONS = {
    "register": "下書き登録",
    "publication.submit": "公開申請",
    "publication.approve": "公開申請を承認",
    "publication.reject": "公開申請を却下",
    "publication.withdraw": "公開申請を取り下げ",
    "publication.policy": "提供ガイドライン変更",
    "publish": "公開",
    "unpublish": "掲載取り下げ",
    "apply": "利用申請",
    "approve": "承認",
    "step.approve": "中間段階を承認",
    "reject": "却下",
    "withdraw": "申請取り下げ",
    "revoke": "権限取消",
    "edit": "掲載内容変更",
    "delete": "API削除",
    "member.add": "ユーザー追加",
    "admin.grant": "管理者権限の付与",
    "admin.revoke": "管理者権限の剥奪",
    "member.delete": "ユーザー削除",
    "profile.invite_set": "招待時のプロフィール登録",
    "profile.self_update": "本人によるプロフィール変更",
    "profile.admin_update": "管理者によるプロフィール変更",
    "task.assign": "審査担当者の変更",
    "inquiry.confirm": "問い合わせの完了",
    "inquiry.reply": "問い合わせ回答",
    "notify": "通知送信",
    "version.retirement": "公開版の提供終了を予約",
    "traffic.configure": "共有送信枠の変更",
    "alert.configure": "ルール変更",
    "alert.trigger": "しきい値到達",
    "invoke.start": "呼び出し開始",
    "invoke.end": "応答",
    "invoke.denied": "呼び出し拒否",
    "invoke.error": "呼び出しエラー",
}


@dataclass(frozen=True)
class RequestAction:
    button: str
    reason: str
    confirm: str = ""


APPROVE = RequestAction(ACTIONS["approve"], "承認・却下理由")
REJECT = RequestAction(ACTIONS["reject"], APPROVE.reason, "却下します")
REVOKE = RequestAction("権限を取り消す", "取消理由", "利用権を取り消します")
WITHDRAW = RequestAction("申請を取り下げる", "取下げ理由", "取り下げます")
REQUEST_ACTIONS = {"approve": APPROVE, "reject": REJECT, "revoke": REVOKE, "withdraw": WITHDRAW}

PUBLISHED_SAVED = "掲載内容を保存しました"
DRAFT_SAVED = "下書きを保存しました。仕様を確認して公開してください。"
DEVICE_TIME = "端末時刻"
ABSOLUTE_PERIOD = "日時指定（UTC）"
