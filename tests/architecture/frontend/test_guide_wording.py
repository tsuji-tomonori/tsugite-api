"""記事が引用する操作名を対応する画面実装に照合し、条件と表示結果の取り違えを検出する。"""

import ast
import re
from functools import cache

from packages.frontend.src.web_app.content.guide_content import BY_ID, GUIDES, QUICK_STARTS
from packages.frontend.src.web_app.content.guide_features import FEATURES
from packages.frontend.src.web_app.content.guide_workflows import WORKFLOWS
from tests.architecture.core.project import ROOT

# 各記事で利用する業務画面・操作。画面名と共通部品の文言も実装から読み取る。
CREDENTIALS = ("pages/consumer/keys", "components/credential_views", "components/credential_scope")
WORKSPACE = (
    "pages/organization/workspace",
    "pages/organization/projects",
    "pages/organization/departments",
    "components/workspace_views",
)
SCREENS = {
    "apply": (
        "content/asset_pages",
        "pages/discover/catalog",
        "components/catalog",
        "components/application",
        "components/api_docs",
        "components/listing_detail",
        "components/requests",
    ),
    "status": (
        "components/requests",
        "components/request_progress",
        "components/work_tabs",
        "pages/tasks/task_board",
    ),
    "credential": CREDENTIALS,
    "keys": CREDENTIALS,
    "invoke": ("components/api_docs", "components/requests", "content/asset_pages"),
    "publish": (
        "pages/provider/inventory",
        "components/listing_editor",
        "components/listing_detail",
        "content/asset_pages",
        "components/requests",
    ),
    "visibility": ("components/listing_detail", "content/asset_pages", "actions/listing_detail"),
    "review": (
        "components/requests",
        "components/work_tabs",
        "components/task_detail",
        "pages/tasks/task_board",
        "components/task_board",
    ),
    "operations": ("components/operation_views", "content/asset_pages"),
    "member": (
        "components/work_tabs",
        "pages/organization/members",
        "components/members",
        "actions/members",
    ),
    "organization": (*WORKSPACE, "components/workspace_members"),
    "limits": (*WORKSPACE, "components/credential_views", "components/credential_scope"),
    "logs": (
        "components/work_tabs",
        "pages/consumer/access_logs",
        "pages/organization/audit_logs",
        "components/activity_filters",
    ),
    "edit": (
        "pages/provider/inventory",
        "components/listing_editor",
        "components/listing_detail",
        "actions/listing_editor",
    ),
    "notice": (
        "pages/tasks/notifications",
        "components/notifications",
        "actions/notifications",
        "components/work_tabs",
    ),
    "metrics": ("pages/organization/metrics", "components/metrics", "components/activity_filters"),
    "alerts": ("pages/organization/alerts", "components/alerts"),
    "rotate": CREDENTIALS,
    "audit": (
        "components/work_tabs",
        "pages/organization/audit_logs",
        "pages/organization/operation_history",
        "components/audit",
        "components/list_layout",
    ),
    "suspend": (*WORKSPACE, "components/workspace"),
}


EDIT_PREVIEW = (
    (
        "pages/provider/inventory",
        "components/listing_detail",
        "components/listing_editor",
        "content/portal_labels",
    ),
    ("提供するAPI", "内容を編集", "変更の影響を確認", "変更を保存"),
)

# 見えているだけでは足りない。各追加機能を、対象画面と手順の要になる操作名で照合する。
FEATURE_SCREENS = {
    "REQ-018/AC-04": (
        (
            "pages/consumer/keys",
            "pages/consumer/key_create",
            "components/credential_views",
            "components/credential_scope",
        ),
        (
            "APIキーを作成",
            "発行条件を確認",
            "API・承認済み環境・操作を選ぶ",
            "承認済みの環境を選ぶ",
            "APIキーを発行",
        ),
    ),
    "REQ-041/AC-02": (
        ("components/listing_editor", "components/listing_detail", "components/product_views"),
        ("内容を編集", "この環境のトークン上限", "適用する上限を確認", "変更を保存"),
    ),
    "REQ-043/AC-04": (
        ("pages/organization/alerts", "components/alerts"),
        ("アラート",),
    ),
    "REQ-048/AC-02": (
        ("components/operation_views", "content/asset_pages"),
        (
            "利用者ごとの操作権限",
            "適用範囲",
            "範囲の権限を開く",
            "対象の利用者",
            "権限を表示",
            "選んだ操作を保存",
        ),
    ),
    "REQ-055/AC-03": (
        ("components/listing_editor", "components/listing_detail", "components/product_views"),
        ("内容を編集", "属性で自動承認", "自動承認する申請者の部署", "承認フロー", "変更を保存"),
    ),
    "REQ-061/AC-02": (
        ("pages/organization/metadata", "components/metadata"),
        (
            "属性一覧",
            "設定を編集",
            "属性値ごとの公開条件",
            "対象の値",
            "選んだ値の名称を見られる人",
            "項目の設定を使用",
            "選んだ値の公開条件を保存",
        ),
    ),
    "REQ-002/AC-02": (
        ("pages/tasks/task_board", "components/task_board"),
        ("自分の対応待ち", "途中段階の判断履歴"),
    ),
    "REQ-028/AC-07": (
        ("pages/organization/projects", "components/workspace_views"),
        ("プロジェクト", "本人が利用できるAPI商品数"),
    ),
    "REQ-032/AC-03": (
        ("components/listing_detail",),
        ("版・環境別の提供状況",),
    ),
    "REQ-035/AC-02": (
        ("pages/tasks/inquiry_create", "components/inquiry_form"),
        ("新しい問い合わせ", "件名（任意）", "問い合わせを送信"),
    ),
    "REQ-052/AC-02": (
        ("components/listing_detail",),
        ("APIを削除", "削除対象の確認", "キャンセル"),
    ),
    "REQ-056/AC-07": (
        ("pages/organization/audit_logs", "components/activity_filters", "components/logs"),
        ("照合するリクエストID", "IDで検索", "業務操作履歴で照合"),
    ),
    "REQ-067/AC-03": (
        ("components/inquiries",),
        ("運営あて", "回答", "回答を送信"),
    ),
    "REQ-067/AC-04": (
        (
            "actions/provider_inquiries",
            "components/listing_detail",
            "components/provider_inquiries",
            "pages/tasks/provider_inquiries",
            "pages/tasks/task_board",
        ),
        (
            "提供元に問い合わせる",
            "提供元に送信",
            "提供元への問い合わせ",
            "担当を設定",
            "担当を保存",
            "自分の対応待ち",
            "回答を送信",
            "回答を確認して完了",
        ),
    ),
    "REQ-070/AC-03": (
        ("components/workspace_lifecycle", "components/workspace_views"),
        ("移管先", "移管の影響を確認", "プロジェクトを移管"),
    ),
    "REQ-001/AC-01": (
        (
            "pages/consumer/key_create",
            "pages/consumer/keys",
            "components/credential_views",
            "components/credential_scope",
        ),
        (
            "APIキーを作成",
            "発行先プロジェクト",
            "発行条件を確認",
            "認証方式",
            "トークンの有効期限（分）",
            "APIキーを発行",
        ),
    ),
    "REQ-001/AC-02": (
        ("pages/consumer/keys", "components/credential_views", "components/credential_scope"),
        ("APIキー一覧", "シークレットを更新", "秘密の表示を閉じる"),
    ),
    "REQ-001/AC-03": (
        ("pages/consumer/keys", "components/credential_views", "components/credential_scope"),
        ("APIキー一覧", "シークレットを更新", "APIキーを失効"),
    ),
    "REQ-007/AC-01": (
        (
            "pages/consumer/api_client",
            "components/console",
            "components/work_tabs",
            "components/manual_request",
        ),
        ("APIクライアント", "承認済みAPI", "API商品", "OpenAPIの操作", "この操作を実行"),
    ),
    "REQ-009/AC-01": (
        ("components/api_docs",),
        ("API仕様", "プロジェクトと利用環境", "短期認証で呼び出す"),
    ),
    "REQ-009/AC-04": (
        ("components/api_docs",),
        ("API仕様", "短期認証で呼び出す"),
    ),
    "REQ-007/AC-02": (
        (
            "pages/consumer/api_client",
            "components/console",
            "components/work_tabs",
            "components/manual_request",
        ),
        (
            "APIクライアント",
            "URL直接入力",
            "リクエストURL",
            "APIキー（任意）",
            "キーを使用しない",
            "指定したURLに送信",
        ),
    ),
    "REQ-010/AC-02": (
        (
            "pages/consumer/api_client",
            "components/console",
            "components/work_tabs",
            "components/manual_request",
        ),
        (
            "APIクライアント",
            "URL直接入力",
            "キーを使用しない",
            "リクエストURL",
            "APIキー（任意）",
            "ヘッダー（任意）",
            "指定したURLに送信",
        ),
    ),
    "REQ-027/AC-01": (
        ("pages/consumer/api_client", "components/console", "components/work_tabs"),
        ("APIクライアント", "承認済みAPI", "API商品"),
    ),
    "REQ-027/AC-11": (
        ("components/console", "components/work_tabs"),
        ("承認済みAPI", "API商品", "認証情報・プロジェクト・環境"),
    ),
    "REQ-027/AC-12": (
        ("components/console", "components/work_tabs"),
        ("承認済みAPI", "認証情報・プロジェクト・環境"),
    ),
    "REQ-027/AC-13": (
        ("components/console", "components/work_tabs"),
        ("OpenAPIの操作", "認証情報・プロジェクト・環境", "この操作を実行"),
    ),
    "REQ-034/AC-03": (
        ("pages/consumer/api_client", "components/console", "components/work_tabs"),
        ("APIクライアント", "承認済みAPI", "API商品", "認証情報・プロジェクト・環境"),
    ),
    "REQ-028/AC-03": (
        (
            "pages/organization/catalog_interest",
            "components/catalog_interest",
            "components/workspace_views",
        ),
        (
            "商品利用状況",
            "集計範囲",
            "集計期間",
            "条件を適用",
            "商品利用状況を閲覧できる人",
        ),
    ),
    "REQ-106/AC-01": (
        (
            *SCREENS["publish"],
            "components/task_detail",
            "content/asset_pages",
            "components/product_views",
            "pages/provider/incoming_requests",
        ),
        ("提供するAPI", "公開申請の進捗", "届いた申請", "判断理由", "この段階を承認"),
    ),
    "REQ-106/AC-03": (
        (
            *SCREENS["publish"],
            "components/requests",
            "components/product_views",
            "components/review_flow",
        ),
        (
            "提供ガイドラインと公開承認の設定",
            "この承認フローを試す",
            "想定する所属部署",
            "経路と担当者を確認",
        ),
    ),
    "REQ-008/AC-02": (
        (*SCREENS["apply"], "components/metadata", "pages/organization/metadata"),
        ("属性一覧", "商品タグの自動分類", "分類辞書を保存", "APIカタログ", "タグ"),
    ),
    "REQ-009/AC-03": (("components/api_docs",), ("API仕様", "データモデル")),
    "REQ-009/AC-05": (
        ("components/api_docs",),
        ("API仕様", "模擬実行（送信しない）"),
    ),
    "REQ-009/AC-06": (
        ("components/listing_detail",),
        ("Python SDKをダウンロード",),
    ),
    "REQ-034/AC-01": (
        ("components/application", "components/product_views", "components/requests"),
        (
            "利用プロジェクト",
            "環境（必須）",
            "申請対象",
            "プロジェクト全員",
            "自分だけ",
            "個人ワークスペース",
            "利用目的",
            "申請する",
        ),
    ),
    "REQ-047/AC-01": (("components/requests",), ("自分の申請",)),
    "REQ-051/AC-01": (
        ("components/listing_detail", "content/asset_pages", "pages/discover/catalog"),
        ("公開範囲と承認ルール", "カタログの公開範囲", "公開先部署", "公開・承認条件を保存"),
    ),
    "REQ-051/AC-02": (
        ("components/listing_detail", "content/asset_pages"),
        (
            "公開先部署",
            "公開先プロジェクト",
            "公開先のメタデータ（いずれかの値に所属）",
            "公開・承認条件を保存",
        ),
    ),
    "REQ-055/AC-01": (
        ("components/listing_editor", "components/product_views"),
        ("承認条件", "同意を必須にする利用規約", "申請項目を追加", "申請項目名", "変更を保存"),
    ),
    "REQ-065/AC-01": (
        ("components/requests", "components/product_views", "pages/provider/incoming_requests"),
        (
            "届いた申請",
            "提供ガイドラインと公開承認の設定",
            "提供ガイドライン",
            "提供ガイドラインと承認順を保存",
            "公開申請の進捗",
        ),
    ),
    "REQ-065/AC-02": (
        (*SCREENS["publish"], "components/product_views"),
        ("提供するAPI", "公開申請を取り下げる", "公開申請する"),
    ),
    "REQ-065/AC-03": (
        (*SCREENS["publish"], "components/listing_editor", "components/product_views"),
        (
            "提供するAPI",
            "内容を編集",
            "承認フロー",
            "申請条件を満たせば自動承認",
            "承認者と順番を指定",
            "カスタム承認の順番",
            "承認段階を追加",
            "承認先",
        ),
    ),
    "REQ-066/AC-02": (
        ("pages/organization/members", "components/members"),
        ("ユーザー管理", "登録ユーザー", "ユーザー名", "権限・アカウントの詳細", "管理者権限を付与"),
    ),
    "REQ-065/AC-04": (
        (
            "pages/tasks/task_board",
            "components/task_board",
            "components/task_detail",
            "content/asset_pages",
            "components/product_views",
        ),
        ("自分の対応待ち", "公開承認依頼", "判断理由", "この段階を承認", "公開版の変更履歴"),
    ),
    "REQ-061/AC-01": (
        ("pages/organization/metadata", "components/metadata"),
        ("属性一覧", "設定を編集", "値の名称を見られる人", "所属者・管理者", "全利用者", "保存"),
    ),
    "REQ-068/AC-01": (WORKSPACE, ("部署", "プロジェクト", "移管・削除")),
    "REQ-069/AC-02": (
        (*WORKSPACE, "components/workspace_members"),
        (
            "部署",
            "プロジェクト",
            "メンバーを追加",
            "ユーザー",
            "登録ユーザーを読み込む",
            "役職",
            "管理権限",
            "所属を保存",
        ),
    ),
    "REQ-025/AC-03": (
        (
            "pages/organization/projects",
            "components/workspace_members",
            "pages/provider/inventory",
            "pages/discover/catalog",
        ),
        ("プロジェクト", "所属を解除", "提供するAPI"),
    ),
    "REQ-070/AC-01": (
        (
            "pages/organization/projects",
            "pages/organization/departments",
            "components/workspace_views",
        ),
        ("プロジェクト", "移管・削除", "移管先"),
    ),
    "REQ-069/AC-03": (
        (*WORKSPACE, "components/workspace_members"),
        ("部署", "プロジェクト", "移管・削除", "移管先", "直接の所属メンバー", "所属を解除"),
    ),
    "REQ-069/AC-04": (
        (*SCREENS["organization"], "components/workspace", "components/workspace_monitor"),
        ("プロジェクト", "直接の所属メンバー", "所属を編集", "所属を解除", "モニタリング"),
    ),
    "REQ-040/AC-02": (
        SCREENS["publish"],
        ("提供するAPI", "APIを登録", "内容を編集", "環境ごとの接続先"),
    ),
    "REQ-053/AC-01": (
        (*SCREENS["edit"], "components/requests"),
        ("提供するAPI", "掲載を取り下げる"),
    ),
    "REQ-003/AC-01": (
        (
            "pages/consumer/access_logs",
            "pages/organization/audit_logs",
            "components/logs",
            "components/activity_filters",
        ),
        (
            "アクセスログ",
            "監査履歴",
            "集計する部署・プロジェクト",
            "条件を適用",
            "アクセスログをダウンロード",
        ),
    ),
    "REQ-056/AC-01": (
        (
            *SCREENS["audit"],
            "pages/organization/audit_logs",
            "components/activity_filters",
            "components/logs",
        ),
        (
            "監査履歴",
            "照合するリクエストID",
            "IDで検索",
            "業務操作履歴で照合",
            "リクエストID",
            "絞り込む",
        ),
    ),
    "REQ-042/AC-03": (
        SCREENS["publish"],
        (
            "提供するAPI",
            "APIを登録",
            "内容を編集",
            "OpenAPIファイル（YAML・JSON、500KB以内）",
            "OpenAPI定義（貼り付け・修正）",
        ),
    ),
    "REQ-043/AC-02": (
        ("pages/provider/inventory", "components/traffic_limits"),
        ("提供するAPI", "共有送信枠を確認", "秒間の持続件数", "同時に許す件数", "送信枠を保存"),
    ),
    "REQ-020/AC-01": (
        (
            "pages/organization/members",
            "pages/organization/profile",
            "components/members",
            "components/profile",
        ),
        (
            "ユーザー管理",
            "ユーザーを追加",
            "追加する",
            "自分のプロフィール",
            "プロフィールを編集",
            "保存する",
        ),
    ),
    "REQ-058/AC-05": (
        ("pages/organization/members", "components/members"),
        ("ユーザー管理", "検索", "ユーザーを追加", "追加する"),
    ),
    "REQ-064/AC-01": (
        (
            "pages/organization/metadata",
            "components/metadata",
            "components/workspace_views",
            "components/workspace_members",
            "components/listing_detail",
            "content/asset_pages",
        ),
        (
            "属性一覧",
            "項目を追加",
            "値を追加",
            "メンバーを追加",
            "公開範囲と承認ルール",
            "公開・承認条件を保存",
        ),
    ),
    "REQ-064/AC-02": (
        ("pages/organization/profile", "components/profile"),
        ("自分のプロフィール", "利用者のメタデータ", "設定されている値", "グループ内の役割"),
    ),
    "REQ-062/AC-01": (("components/notifications",), ("既読にする",)),
    "REQ-062/AC-02": (
        ("components/notifications", "components/work_tabs"),
        ("利用者に通知を送る", "送信先", "送信先のAPIと利用プロジェクト"),
    ),
    "REQ-091/AC-07": (
        ("components/login_views",),
        ("ログイン",),
    ),
    "REQ-094/AC-02": (
        ("pages/tasks/task_board", "components/task_board", "components/task_detail"),
        ("自分の対応待ち", "審査タスクの表示", "すべての宛先", "完了", "途中段階の判断履歴"),
    ),
    "REQ-094/AC-04": (
        ("pages/tasks/task_board", "components/task_board", "components/task_detail"),
        ("自分の対応待ち", "回答", "回答を送信", "利用者確認待ち"),
    ),
    "REQ-094/AC-05": (
        ("pages/tasks/task_board", "components/task_detail"),
        ("タスク", "担当者を変更", "担当者", "担当を保存", "未割当"),
    ),
    "REQ-094/AC-06": (
        ("pages/tasks/task_board", "components/task_board", "components/task_detail"),
        ("タスク", "利用者確認待ち", "回答を確認して完了"),
    ),
    "REQ-028/AC-02": (
        ("pages/consumer/dashboard", "components/dashboard"),
        (
            "利用状況",
            "直近24時間の呼び出し",
            "自分の最近の呼び出し",
            "メトリクスを取得できませんでした。",
            "利用状況を再読み込み",
        ),
    ),
    "REQ-091/AC-08": (
        ("pages/organization/metrics", "components/metrics"),
        ("メトリクス", "月間p95応答時間", "提供環境", "月間p95を集計"),
    ),
    "REQ-032/AC-02": (
        ("components/listing_detail", "components/version_retirement", "components/notifications"),
        (
            "同じ商品の新版を登録",
            "旧版の提供終了を予約",
            "終了する環境",
            "移行先のAPI識別名",
            "終了日時（タイムゾーン付き）",
            "提供終了を予約",
            "関連するAPIを開く",
            "移行先の版を開く",
            "利用申請へ進む",
        ),
    ),
    "REQ-049/AC-01": (
        ("pages/provider/inventory", "components/product_views", "components/listing_detail"),
        ("提供するAPI", "公開申請の進捗", "公開申請を取り下げる"),
    ),
    "REQ-050/AC-01": (
        (
            *SCREENS["edit"],
            "components/listing_editor",
            "components/requests",
            "pages/tasks/my_requests",
        ),
        ("提供するAPI", "内容を編集", "API名", "変更を保存", "自分の申請", "APIを開く"),
    ),
    "REQ-050/AC-03": EDIT_PREVIEW,
    "REQ-050/AC-04": (
        ("components/listing_detail", "components/listing_editor"),
        ("内容を編集", "変更の影響を確認"),
    ),
    "REQ-092/AC-03": EDIT_PREVIEW,
    "REQ-036/AC-01": (("runtime/portal_shell",), ("メッセージを閉じる",)),
    "REQ-014/AC-01": (
        ("pages/discover/catalog", "components/catalog", "components/api_docs"),
        ("APIカタログ", "キーワードで検索", "API仕様", "API操作一覧", "レスポンス"),
    ),
    "REQ-038/AC-02": (
        ("pages/discover/catalog", "components/catalog"),
        ("APIカタログ", "キーワードで検索", "詳細な検索条件", "タグ", "検索", "提供元", "環境"),
    ),
    "REQ-033/AC-01": (
        ("pages/discover/chat", "components/chat_views"),
        ("チャット", "質問", "質問を送信", "ガイドで確認"),
    ),
    "REQ-033/AC-02": (
        ("pages/discover/chat", "components/chat_views"),
        ("チャット", "質問", "質問を送信", "この質問を運営に送信"),
    ),
    "REQ-033/AC-04": (
        ("pages/discover/chat", "components/chat_views"),
        ("チャット", "質問を送信", "ガイドで確認"),
    ),
    "REQ-033/AC-03": (
        ("pages/discover/home", "components/home", "components/chat_views"),
        ("ホーム", "チャットで質問する", "質問を送信"),
    ),
}


@cache
def screen_literals(module: str) -> set[str]:
    path = ROOT / "packages/frontend/src/web_app" / module
    source = (path / "__init__.py" if path.is_dir() else path.with_suffix(".py")).read_text()
    return {
        node.value.strip()
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def test_all_guide_references_match_their_screens():
    """全記事の本文・結果・クイックスタートにある引用名を実装または実画面で照合する同じ手順の赤枠に限定する。"""
    assert SCREENS.keys() == BY_ID.keys()
    for guide in GUIDES:
        labels = set().union(
            *(screen_literals(m) for m in (*SCREENS[guide.id], "content/portal_labels"))
        )
        quick_start = QUICK_STARTS[guide.role][1].get(guide.id, "")
        for text in (guide.prerequisite, guide.result, guide.caption, quick_start):
            assert set(re.findall("［([^］]+)］", text)) <= labels, (guide.id, text)
        for number, step in enumerate(guide.walkthrough, 1):
            quoted = set(re.findall("［([^］]+)］", step.instruction))
            assert quoted <= labels.union(step.targets), (guide.id, number, quoted - labels)

    assert FEATURES.keys() == FEATURE_SCREENS.keys()
    # 業務は複数の画面をまたぐ。記事やガイド自身の引用を画面上の操作名として数えない。
    base = ROOT / "packages/frontend/src/web_app"
    controls = set().union(
        *(
            screen_literals(str(path.relative_to(base).with_suffix("")))
            for path in base.rglob("*.py")
            if not path.stem.startswith("guide")
        )
    )
    controls.update(label for g in GUIDES for s in g.walkthrough for label in s.targets)
    for workflow in WORKFLOWS:
        for key, instruction in workflow.points:
            unknown = set(re.findall("［([^］]+)］", instruction)) - controls
            assert not unknown, f"[video-label] {key} {sorted(unknown)}"
    for key, feature in FEATURES.items():
        modules, essential = FEATURE_SCREENS[key]
        labels = set().union(*(screen_literals(module) for module in modules))
        procedure_labels = set(re.findall("［([^］]+)］", feature.procedure))
        quoted = procedure_labels | set(re.findall("［([^］]+)］", feature.result))
        assert quoted <= labels, f"[guide-feature-unknown-label] {key}: {sorted(quoted - labels)}"
        missing = set(essential) - procedure_labels
        assert not missing, f"[guide-feature-missing-action] {key}: {sorted(missing)}"


def test_guide_explains_review_outcomes_and_time_basis():
    """同じ画面に存在する理由欄や保存メッセージを取り違えたり、一覧の時刻をUTCと説明したりすると失敗する。"""
    review, revoke = BY_ID["review"].steps[1:]
    assert "［承認・却下理由］" in review and "［却下］" in review and "確認画面" in review
    assert revoke.index("［取消理由］") < revoke.index("［権限を取り消す］") < revoke.index("確認画面")
    result = BY_ID["edit"].result
    assert "下書きに戻った場合は［下書きを保存しました。仕様を確認して公開してください。］" in result
    assert "公開を維持した場合は［掲載内容を保存しました］" in result
    assert "集計とログ一覧は端末時刻" in BY_ID["metrics"].result
    assert "［日時指定（UTC）］の検索条件はUTC" in BY_ID["metrics"].result
    assert "記録時刻（端末時刻）" in BY_ID["audit"].steps[2]
    assert "一覧の記録時刻は端末時刻" in BY_ID["logs"].steps[2]
