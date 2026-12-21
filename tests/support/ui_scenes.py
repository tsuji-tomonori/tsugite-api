"""業務デモ第1〜20編の場面ごとに、関連するブラウザー試験と個別に照合した操作を定義する。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scene:
    seconds: float
    action: str
    case: str | None
    narrow: bool = False
    key: str = ""
    boundary: str = ""
    capture_role: str = ""
    capture_route: str = ""
    capture_cases: tuple[tuple[str, int, str], ...] = ()


@dataclass(frozen=True)
class Journey:
    issue: int
    title: str
    requirements: tuple[int, ...]
    routes: tuple[str, ...]
    linked: tuple[str, ...]
    scenes: tuple[Scene, ...]


CAPTURE_WIDTHS = {"mobile": 390, "standard": 1280, "wide": 1440}
CAPTURE_THEMES = ("light", "dark")
DEFAULT_CAPTURE_CASES = tuple(
    (f"{label}-{theme}", width, theme)
    for label, width in CAPTURE_WIDTHS.items()
    for theme in CAPTURE_THEMES
)
PRODUCT_CANCEL_CAPTURES = tuple(
    ("", width, theme) for width in CAPTURE_WIDTHS.values() for theme in CAPTURE_THEMES
)
PRODUCT_DRAFT_CAPTURES = tuple(
    (f"{label}-{theme}", width, theme)
    for label, width in (("narrow", 390), ("standard", 1280), ("wide", 1440))
    for theme in CAPTURE_THEMES
)


def scene_image(issue: int, seconds: float, role: str, width: int, theme: str) -> str:
    """台帳の場面・役割・幅・テーマごとに衝突しない画像名を返す。"""
    point = f"{seconds:g}".replace(".", "-")
    return f"scene-{issue}-{point}-{role}-{width}-{theme}"


JOURNEYS = (
    Journey(
        435,
        "初回ログインとプロフィール",
        (25, 26, 20, 23, 36),
        ("profile",),
        ("home",),
        (
            Scene(0, "ログイン", "test_portal_login_on_mobile", narrow=True),
            Scene(3, "初回設定", "test_login_route_baseline", narrow=True),
            Scene(6.5, "認証アプリ", "test_mfa_registration_codes", narrow=True),
            Scene(11, "プロフィール", "test_profile_preview_keeps_edits", narrow=True),
            Scene(15, "表示を切替", "test_profile_preview_keeps_edits", narrow=True),
            Scene(19, "結果を閉じる", "test_profile_preview_keeps_edits", narrow=True, key="Enter"),
            Scene(22, "登録完了", "test_member_profile_management"),
        ),
    ),
    Journey(
        436,
        "横断検索・タグ・ガイドとスマホ表示",
        (93, 8, 22, 24, 38),
        ("guide", "guide/"),
        ("catalog", "api/", "home"),
        (
            Scene(
                0,
                "横断検索",
                "test_catalog_demo_search_tags_comparison",
                key="ArrowDown",
                capture_role="consumer",
                capture_route="catalog",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
            Scene(
                4,
                "使い方ガイド",
                "test_usage_guide",
                narrow=True,
                boundary="ガイドの遷移先を許可画面に限定",
            ),
            Scene(
                9,
                "タグで絞り込む",
                "test_catalog_demo_search_tags_comparison",
                narrow=True,
                capture_role="consumer",
                capture_route="catalog",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
            Scene(
                13,
                "候補を比較",
                "test_catalog_demo_search_tags_comparison",
                narrow=True,
                capture_role="consumer",
                capture_route="catalog",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
            Scene(16.5, "スマートフォン", "test_large_catalog", narrow=True, key="Enter"),
            Scene(19.5, "横スクロール", "test_mobile_catalog_comparison", narrow=True, key="ArrowRight"),
        ),
    ),
    Journey(
        437,
        "チャット検索と問い合わせ",
        (33, 15, 16, 17, 35, 12, 94),
        ("chat", "inquiries", "inquiries/create"),
        ("home", "logs/", "tasks", "tasks/"),
        (
            Scene(0, "日本語で相談", "test_home_chat_and_inquiry", narrow=True, key="Enter"),
            Scene(4, "回答を待つ", "test_home_chat_and_inquiry", narrow=True),
            Scene(
                6, "候補を比較", "test_home_chat_and_inquiry", narrow=True, boundary="未公開商品を除外"
            ),
            Scene(11, "運営に引き継ぐ", "test_home_chat_and_inquiry", narrow=True, key="Enter"),
            Scene(15, "受付番号を確認", "test_home_chat_and_inquiry", narrow=True),
            Scene(
                18,
                "履歴で確認",
                "test_own_inquiry_receipt_status",
                narrow=True,
                key="Enter",
                boundary="他人の問い合わせ詳細を拒否",
            ),
            Scene(21, "新しく質問", "test_submit_from_inquiries", narrow=True),
            Scene(25, "履歴に追加", "test_submit_from_inquiries", narrow=True),
        ),
    ),
    Journey(
        438,
        "倉庫在庫の検索・申請と承認状況",
        (38, 31, 34, 30, 8, 24, 27),
        ("catalog", "api/", "apply/"),
        ("mine", "console"),
        (
            Scene(0, "必要なAPIを探す", "test_large_catalog", narrow=True, key="Enter"),
            Scene(
                5.5,
                "仕様を確認",
                "test_public_docs_parameter_examples_before_approval",
                narrow=True,
                key="Enter",
                boundary="未承認の実行操作を非表示",
            ),
            Scene(10, "利用を申請", "test_application_summary_tracks_choices", narrow=True),
            Scene(15.5, "利用を申請", "test_publish_and_apply_from_product_page", narrow=True),
            Scene(
                22,
                "進捗を確認",
                "test_applicant_identifies_parallel_review_stages",
                narrow=True,
                key="Enter",
            ),
        ),
    ),
    Journey(
        439,
        "申請の取り下げと再申請",
        (29, 92, 30, 34),
        ("mine",),
        ("api/", "apply/", "tasks"),
        (
            Scene(
                0,
                "申請の取り下げ",
                "test_request_demo_scenes",
                key="Enter",
                capture_role="consumer",
                capture_route="mine",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
            Scene(4, "理由を記入", "test_withdraw_pending", key="Enter"),
            Scene(
                8,
                "別の申請を修正",
                "test_request_demo_scenes",
                narrow=True,
                capture_role="consumer",
                capture_route="mine",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
            Scene(
                12,
                "入力を引き継ぐ",
                "test_request_demo_scenes",
                narrow=True,
                capture_role="consumer",
                capture_route="apply/",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
            Scene(
                16,
                "再申請",
                "test_request_demo_scenes",
                narrow=True,
                capture_role="consumer",
                capture_route="apply/",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
            Scene(
                19,
                "状況を確認",
                "test_request_demo_scenes",
                narrow=True,
                key="Space",
                capture_role="consumer",
                capture_route="mine",
                capture_cases=DEFAULT_CAPTURE_CASES,
            ),
        ),
    ),
    Journey(
        440,
        "短期Bearerとアプリ認証",
        (18, 6, 11, 37, 13, 1, 41),
        ("keys", "keys/create"),
        ("console", "console/"),
        (
            Scene(0, "キーを作成", "test_bearer_validity_timeline", narrow=True, key="Enter"),
            Scene(4, "期限を設定", "test_bearer_validity_timeline", narrow=True, key="ArrowDown"),
            Scene(8, "発行結果", "test_credentials_console"),
            Scene(11.5, "アプリ認証", "test_credentials_console"),
            Scene(15.5, "操作を限定", "test_person_operation_console"),
            Scene(19.5, "発行内容を確認", "test_credentials_console", narrow=True),
        ),
    ),
    Journey(
        441,
        "API仕様・実行・履歴からの再開",
        (14, 31, 9, 27, 7, 10, 107),
        ("console", "console-history", "console/"),
        ("api/", "keys", "logs"),
        (
            Scene(
                0,
                "操作を展開",
                "test_public_docs_parameter_examples_before_approval",
                narrow=True,
                key="Enter",
                boundary="未承認の実行操作を非表示",
            ),
            Scene(4, "API Docsで実行", "test_openapi_key_console"),
            Scene(8, "応答を確認", "test_openapi_key_console", narrow=True),
            Scene(12, "操作を引き継ぐ", "test_openapi_key_console"),
            Scene(16, "URLを直接指定", "test_openapi_key_console", narrow=True, key="Enter"),
            Scene(19, "キーを選択", "test_openapi_key_console", narrow=True),
            Scene(
                23, "結果を確認", "test_openapi_key_console", narrow=True, boundary="失効したキーを拒否"
            ),
            Scene(27, "履歴から再開", "test_openapi_key_console"),
            Scene(31, "送信前に確認", "test_openapi_key_console"),
            Scene(35, "再実行の結果", "test_openapi_key_console", narrow=True, key="Enter"),
        ),
    ),
    Journey(
        442,
        "利用状況からログを調査",
        (19, 28, 21, 39, 12),
        ("dashboard", "logs", "logs/", "catalog-interest", "metrics"),
        ("projects", "projects/", "inquiries/create"),
        (
            Scene(0, "所属を確認", "test_consumer_project_directory", boundary="未所属の詳細を非表示"),
            Scene(4, "利用状況", "test_governance_console"),
            Scene(9, "本人の履歴", "test_access_log_detail_and_support", narrow=True, key="Enter"),
            Scene(13, "エラーを調査", "test_metrics_open_latest_matching_log_window"),
            Scene(17, "IDを引き継ぐ", "test_access_log_detail_and_support"),
            Scene(21, "送信完了", "test_access_log_detail_and_support"),
        ),
    ),
    Journey(
        443,
        "タスクから申請を審査・承認",
        (94, 47, 2, 17),
        ("inbox", "tasks", "tasks/"),
        ("mine", "inquiries", "notifications"),
        (
            Scene(0, "依頼を選択", "test_assign_review_from_board", narrow=True, key="Enter"),
            Scene(
                3.5,
                "申請を審査",
                "test_assign_review_from_board",
                narrow=True,
                boundary="他人の担当時は承認不可",
            ),
            Scene(8, "理由を記録", "test_ordered_review"),
            Scene(13.5, "承認を確定", "test_assign_review_from_board"),
            Scene(17.5, "完了を確認", "test_personal_review_board", boundary="他人の判断を除外"),
        ),
    ),
    Journey(
        444,
        "商品登録とOpenAPIの検証",
        (40, 54, 115, 92, 98, 42, 8, 24),
        ("inventory", "edit/", "register"),
        ("api/",),
        (
            Scene(0, "作成を開始", "test_publish_and_apply_from_product_page"),
            Scene(
                3,
                "キャンセル",
                "test_product_registration_cancel_restores_inventory",
                narrow=True,
                key="Enter",
                capture_role="provider",
                capture_route="register",
                capture_cases=PRODUCT_CANCEL_CAPTURES,
            ),
            Scene(
                6,
                "一覧に復帰",
                "test_product_registration_cancel_restores_inventory",
                narrow=True,
                key="Enter",
                capture_role="provider",
                capture_route="inventory",
                capture_cases=PRODUCT_CANCEL_CAPTURES,
            ),
            Scene(9, "エラーを修正", "test_editor_keeps_input_on_error_and_session_expiry", key="Enter"),
            Scene(
                13, "識別名を設定", "test_editor_keeps_input_on_error_and_session_expiry", key="Enter"
            ),
            Scene(17, "説明を編集", "test_product_description_round_trip"),
            Scene(22, "仕様を登録", "test_check_definition_before_publication"),
            Scene(
                27,
                "下書き保存",
                "test_definition_examples_keep_saved_yaml",
                narrow=True,
                capture_role="provider",
                capture_route="api/",
                capture_cases=PRODUCT_DRAFT_CAPTURES,
            ),
        ),
    ),
    Journey(
        445,
        "公開範囲と環境別の利用条件",
        (51, 55, 44, 46, 41, 106),
        (),
        ("edit/", "register", "api/"),
        (
            Scene(0, "公開範囲", "test_provider_policy_console"),
            Scene(4, "環境別の条件", "test_provider_keeps_distinct_review_routes"),
            Scene(8, "自動承認", "test_apply_environment_requirements_before_auto_approval"),
            Scene(13, "手動審査の順序", "test_provider_keeps_distinct_review_routes"),
            Scene(17, "有効期間を制限", "test_provider_shortens_token_lifetime"),
            Scene(21, "設定を保存", "test_provider_policy_console"),
        ),
    ),
    Journey(
        446,
        "公開申請と接続確認の再試行",
        (49, 42, 65, 106),
        (),
        ("inventory", "api/", "inbox", "tasks", "tasks/"),
        (
            Scene(0, "公開を申請", "test_publish_and_apply_from_product_page"),
            Scene(4, "進捗を追う", "test_publish_and_apply_from_product_page"),
            Scene(8, "管理者の判断", "test_retry_publication_check_from_task", key="Enter"),
            Scene(12, "接続失敗から復旧", "test_retry_publication_check_from_task", key="Enter"),
            Scene(17, "接続に成功", "test_retry_publication_check_from_task", key="Enter"),
            Scene(20, "提供者の一覧", "test_provider_inventory_states", narrow=True, key="Enter"),
        ),
    ),
    Journey(
        447,
        "新版への移行と提供終了",
        (50, 32, 53, 52, 92),
        ("version-retirement/",),
        ("api/", "inventory", "edit/", "notifications"),
        (
            Scene(0, "説明を更新", "test_name_edit_preserves_listing_and_requests"),
            Scene(
                4, "変更の影響", "test_provider_reviews_impact_before_saving", narrow=True, key="Enter"
            ),
            Scene(9, "新版の公開後", "test_release_history"),
            Scene(14, "移行の案内", "test_migrate_to_new_version", narrow=True, key="Enter"),
            Scene(18, "新規受付を終了", "test_governance_console"),
            Scene(22, "既存利用を維持", "test_name_edit_preserves_listing_and_requests"),
            Scene(25.5, "移行が完了した後", "test_migrate_to_new_version", narrow=True, key="Enter"),
            Scene(29.5, "削除対象の確認", "test_governance_console"),
            Scene(33.5, "削除完了", "test_governance_console"),
        ),
    ),
    Journey(
        448,
        "利用上限・操作制限と利用権の取消",
        (43, 48, 45, 47, 98),
        ("alerts", "alerts/create", "managed-grants"),
        ("inventory", "edit/", "inbox"),
        (
            Scene(0, "利用上限を設定", "test_provider_changes_traffic_limits"),
            Scene(4, "上限に達した場合", "test_governance_console"),
            Scene(9, "操作を選択", "test_person_operation_console"),
            Scene(
                13,
                "許可範囲を保存",
                "test_person_operation_console",
                boundary="変更後は既存トークンを拒否",
            ),
            Scene(16.5, "利用権を整理", "test_ordered_review"),
            Scene(20.5, "取消理由", "test_ordered_review"),
            Scene(24.5, "取消完了", "test_ordered_review", boundary="取消後の呼び出しを拒否"),
        ),
    ),
    Journey(
        449,
        "部署の承認・無人実行と利用管理",
        (5, 2, 1, 3, 4),
        ("workspace",),
        (
            "departments",
            "departments/",
            "departments/monitor/",
            "projects/",
            "projects/monitor/",
            "tasks",
            "tasks/",
            "keys",
            "keys/create",
            "audit-logs",
            "managed-grants",
        ),
        (
            Scene(0, "担当範囲を確認", "test_workspace_key_console"),
            Scene(4, "委任を受けて判断", "test_provider_policy_console"),
            Scene(9, "判断履歴", "test_ordered_review"),
            Scene(12, "最終承認後", "test_project_leader_rotates_and_retires_system_credential"),
            Scene(17, "発行結果", "test_project_leader_rotates_and_retires_system_credential"),
            Scene(
                21,
                "実行後の監査",
                "test_lead_access_audit",
                narrow=True,
                boundary="配下だけを出力し担当解除後は非表示",
                capture_role="leader",
                capture_route="audit-logs",
            ),
            Scene(25, "保守時の停止", "test_workspace_key_console"),
            Scene(28.5, "停止を確定", "test_workspace_key_console", boundary="停止中の転送を拒否"),
            Scene(32, "保守後に再開", "test_workspace_key_console"),
            Scene(35.5, "再開を確認", "test_workspace_key_console"),
        ),
    ),
    Journey(
        450,
        "リクエストの照合と監査記録の保存",
        (56, 57, 3, 21, 24),
        ("audit", "audit-logs", "audit-logs/"),
        ("logs", "logs/"),
        (
            Scene(
                0,
                "IDを検索",
                "test_audit_export_notice",
                narrow=True,
                capture_role="auditor",
                capture_route="audit-logs",
            ),
            Scene(4, "対象を特定", "test_five_action_trace", narrow=True),
            Scene(
                8,
                "開始と応答",
                "test_audit_export_notice",
                narrow=True,
                key="Enter",
                capture_role="auditor",
                capture_route="audit",
            ),
            Scene(
                13,
                "承認理由を照合",
                "test_audit_export_notice",
                narrow=True,
                capture_role="auditor",
                capture_route="audit",
            ),
            Scene(
                18,
                "業務監査を保存",
                "test_audit_export_notice",
                narrow=True,
                capture_role="auditor",
                capture_route="audit",
            ),
            Scene(21.5, "アクセスログ", "test_auditor_cross_checks_exports"),
            Scene(25.5, "保存結果", "test_auditor_cross_checks_exports"),
        ),
    ),
    Journey(
        451,
        "利用者・管理権限と属性の設定",
        (63, 66, 64, 61, 20, 98),
        (
            "members",
            "member-profile/",
            "members/create",
            "members/manage/",
            "metadata",
            "metadata/",
            "attributes/",
        ),
        ("profile", "departments", "projects"),
        (
            Scene(0, "利用者の追加", "test_member_profile_management"),
            Scene(3, "連絡先を登録", "test_invite_email_and_profile_edits"),
            Scene(7, "管理者の交代", "test_manage_admin_role", key="Enter"),
            Scene(
                11,
                "所属を維持",
                "test_first_admin_grant_preserves_existing_account",
                boundary="同名の別人に付与しない",
            ),
            Scene(14, "属性を設定", "test_metadata_assignment_console"),
            Scene(18, "公開条件を設定", "test_metadata_supervisor_console"),
            Scene(23, "退任時の操作", "test_manage_admin_role"),
            Scene(27, "削除を確認", "test_governance_console"),
            Scene(31, "削除後の一覧", "test_governance_console"),
        ),
    ),
    Journey(
        452,
        "部署配属とプロジェクトの統合",
        (69, 71, 70, 68, 5, 24, 98),
        (
            "departments",
            "departments/",
            "departments/create",
            "departments/edit/",
            "departments/member/",
            "departments/monitor/",
            "projects",
            "projects/",
            "projects/create",
            "projects/edit/",
            "projects/member/",
            "projects/monitor/",
        ),
        ("workspace", "members", "metadata"),
        (
            Scene(
                0,
                "部署の一覧",
                "test_workspace_summary_pages",
                narrow=True,
                capture_role="admin",
                capture_route="departments",
            ),
            Scene(
                4,
                "兼務を登録",
                "test_workspace_summary_pages",
                narrow=True,
                capture_role="admin",
                capture_route="departments/member/",
            ),
            Scene(
                8,
                "プロジェクト一覧",
                "test_workspace_summary_pages",
                narrow=True,
                capture_role="admin",
                capture_route="projects",
            ),
            Scene(
                12,
                "移管先を選択",
                "test_workspace_lifecycle_previews",
                narrow=True,
                capture_role="admin",
                capture_route="projects/",
            ),
            Scene(16, "統合を確認", "test_project_transfer_keeps_usage_from_the_legacy_url"),
            Scene(20, "統合結果", "test_project_transfer_keeps_usage_from_the_legacy_url"),
            Scene(
                25,
                "未使用を確認",
                "test_workspace_lifecycle_previews",
                narrow=True,
                capture_role="admin",
                capture_route="projects/",
            ),
            Scene(29, "廃止の確認", "test_retire_workspace_units"),
            Scene(33, "整理完了", "test_retire_workspace_units"),
        ),
    ),
    Journey(
        453,
        "公開審査の並列化と経路の試行",
        (65, 106),
        (),
        ("inbox", "edit/", "register", "tasks", "tasks/"),
        (
            Scene(
                0,
                "公開条件を編集",
                "test_design_review_flow",
                narrow=True,
                key="Enter",
                boundary="提供者には管理者用の入口と編集欄を表示しない",
                capture_role="admin",
                capture_route="inbox",
            ),
            Scene(
                3.5,
                "並列審査を追加",
                "test_design_review_flow",
                narrow=True,
                key="Enter",
                capture_role="admin",
                capture_route="inbox",
            ),
            Scene(
                8.5,
                "承認順を確認",
                "test_design_review_flow",
                narrow=True,
                capture_role="admin",
                capture_route="inbox",
            ),
            Scene(
                12,
                "経路を試す",
                "test_design_review_flow",
                narrow=True,
                key="Enter",
                capture_role="admin",
                capture_route="inbox",
            ),
            Scene(
                17.5,
                "経路を試す",
                "test_design_review_flow",
                narrow=True,
                key="Enter",
                capture_role="admin",
                capture_route="inbox",
            ),
            Scene(
                22.5,
                "変更を保存",
                "test_design_review_flow",
                narrow=True,
                key="Enter",
                capture_role="admin",
                capture_route="inbox",
            ),
        ),
    ),
    Journey(
        454,
        "問い合わせ回答・アクセス停止と周知",
        (67, 59, 62, 17, 94, 98),
        ("notifications", "notifications/create"),
        ("chat", "inquiries", "inquiries/create", "tasks", "tasks/", "alerts", "managed-grants"),
        (
            Scene(0, "運営あての質問", "test_notification_task_board", key="Enter"),
            Scene(5, "回答を送信", "test_notification_task_board", key="Enter"),
            Scene(
                8,
                "利用者側の確認",
                "test_own_inquiry_receipt_status",
                narrow=True,
                key="Enter",
                boundary="他人の問い合わせ詳細を拒否",
            ),
            Scene(12, "別件の初動", "test_admin_stops_target_after_denial"),
            Scene(
                16.5,
                "影響範囲を確認",
                "test_admin_stops_target_after_denial",
                boundary="提供者による停止を拒否",
            ),
            Scene(21.5, "停止を確認", "test_admin_stops_target_after_denial", boundary="対象だけを停止"),
            Scene(
                25.5,
                "利用者に周知",
                "test_notification_read_state_is_personal",
                narrow=True,
                capture_role="admin",
                capture_route="notifications/create",
            ),
            Scene(
                29.5,
                "配信結果",
                "test_notification_read_state_is_personal",
                narrow=True,
                capture_role="admin",
                capture_route="notifications",
            ),
            Scene(
                32.5,
                "通知を受信",
                "test_notification_read_state_is_personal",
                narrow=True,
                capture_role="consumer",
                capture_route="notifications",
            ),
            Scene(
                36.5,
                "既読に変更",
                "test_notification_read_state_is_personal",
                narrow=True,
                boundary="既読を本人に限定",
                capture_role="consumer",
                capture_route="notifications",
            ),
        ),
    ),
)
