"""業務画面の受入試験が担当するガイド記事と手順の対応。"""

# 実際の業務画面で操作・結果を確認するテストと、担当する記事の手順番号。
OPERATIONS: dict[str, dict[str, tuple[int, ...]]] = {
    "test_product_publication.py::test_publish_and_apply_from_product_page": {
        "apply": (1, 2, 3, 4, 5),
        "publish": (1, 2, 3, 4, 5),
    },
    "test_portal.py::test_user_flow": {
        "status": (3,),
        "invoke": (1, 2, 5),
        "publish": (5, 6),
        "review": (1, 2),
    },
    "test_requirement_flows.py::test_applicant_tracks_review": {"status": (1, 2)},
    "test_requirement_flows.py::test_withdraw_pending": {"status": (4,)},
    "test_credentials_console.py::test_credentials_console": {
        "credential": (1, 2, 3, 4),
        "keys": (1, 2, 3),
        "limits": (1, 2, 3),
        "rotate": (1, 2, 3),
    },
    "test_api_docs.py::test_openapi_key_console": {"invoke": (2, 3, 4)},
    "test_delegation_console.py::test_provider_policy_console": {
        "visibility": (1, 2, 3),
        "publish": (6,),
    },
    "test_requirement_flows.py::test_ordered_review": {"review": (2, 3)},
    "test_operation_console.py::test_person_operation_console": {"operations": (1, 2, 3)},
    "test_portal.py::test_governance_console": {
        "member": (1, 2, 3),
        "notice": (1, 2),
        "metrics": (1, 2),
        "alerts": (1, 2, 3),
    },
    "test_admin_roles.py::test_manage_admin_role": {"member": (4,)},
    "test_workspace_console.py::test_workspace_key_console": {
        "organization": (1, 2, 3, 4),
        "suspend": (1, 2, 3),
    },
    "test_requirement_flows.py::test_access_log_calendar_period": {"logs": (1,)},
    "test_requirement_flows.py::test_access_log_detail_and_support": {"logs": (3,)},
    "test_requirement_flows.py::test_release_history": {"edit": (1, 2, 3)},
    "test_requirement_flows.py::test_auditor_cross_checks_exports": {"logs": (2,), "audit": (1, 2, 3)},
}

FEATURE_CASES = {
    "REQ-009/AC-03": "test_api_docs.py::test_schema_colors_and_native_copy",
    "REQ-009/AC-05": "test_api_docs.py::test_openapi_key_console",
    "REQ-009/AC-06": "test_api_docs.py::test_openapi_key_console",
    "REQ-034/AC-01": "test_reapply_shortcut.py::test_submit_selected_application_target",
    "REQ-047/AC-01": "test_reapply_shortcut.py::test_applicant_reads_both_decision_reasons",
    "REQ-056/AC-01": "test_audit_shortcut.py::test_audit_attribution_and_reason",
    "REQ-042/AC-03": "test_product_publication.py::test_definition_examples_keep_saved_yaml",
    "REQ-043/AC-02": "test_traffic_limits.py::test_provider_changes_traffic_limits",
    "REQ-020/AC-01": "test_member_profile_console.py::test_invite_email_and_profile_edits",
    "REQ-058/AC-05": "test_member_profile_console.py::test_member_directory_retry_keeps_search_and_invitation",
    "REQ-064/AC-02": "test_metadata_console.py::test_metadata_assignment_console",
    "REQ-062/AC-01": "test_requirement_flows.py::test_notification_read_state_is_personal",
    "REQ-062/AC-02": "test_requirement_flows.py::test_unregistered_notice_recipient_shows_project_id",
    "REQ-091/AC-07": "test_portal.py::test_old_browser_session_requires_sign_in",
    "REQ-094/AC-05": "test_requirement_flows.py::test_assign_review_from_board",
    "REQ-094/AC-06": "test_requirement_flows.py::test_notification_task_board",
    "REQ-028/AC-02": "test_requirement_flows.py::test_dashboard_recovers_after_metrics_only_failure",
    "REQ-091/AC-08": "test_monthly_latency.py::test_monthly_latency_view",
    "REQ-032/AC-02": "test_version_migration.py::test_migrate_to_new_version",
    "REQ-049/AC-01": "test_product_publication.py::test_provider_sees_next_review_after_termination",
    "REQ-050/AC-03": "test_requirement_flows.py::test_provider_reviews_impact_before_saving",
    "REQ-050/AC-04": "test_requirement_flows.py::test_release_history",
    "REQ-092/AC-03": "test_requirement_flows.py::test_provider_reviews_impact_before_saving",
    "REQ-036/AC-01": "test_portal.py::test_close_result_banner_keeps_draft",
    "REQ-038/AC-02": "test_portal.py::test_large_catalog",
    "REQ-033/AC-03": "test_portal.py::test_home_chat_and_inquiry",
}
