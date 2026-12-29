"""要件の検証区分と独立した有限決定表を検査する。"""

import os
from dataclasses import replace
from pathlib import Path

import pytest

from packages.tools.design.formal_case_model import CASES
from packages.tools.design.requirement_formalization import (
    PORTAL_ACTIONS,
    ApprovalState,
    VerificationKind,
    approval_allowed,
    approval_decisions,
    approval_transition,
    formalizations,
    invocation_decisions,
    portal_decisions,
    quality_counterexamples,
    quality_scope,
    render_quality_report,
    render_report,
    validate_decisions,
)
from packages.tools.design.requirement_model import REQUIREMENTS

BOUNDARIES = {
    "environment": frozenset({"sandbox", "production"}),
    "foreign_approved": frozenset({False, True}),
    "approved": frozenset({False, True}),
    "member": frozenset({False, True}),
    "personal": frozenset({False, True}),
    "audience": frozenset({False, True}),
    "stopped": frozenset({False, True}),
}

APPROVAL_BOUNDARIES = {
    "environment": frozenset({"sandbox", "production"}),
    "foreign_completed": frozenset({False, True}),
    "required": frozenset({False, True}),
    "first": frozenset({False, True}),
    "second": frozenset({False, True}),
    "finished": frozenset({False, True}),
    "node": frozenset({0, 1, 2}),
    "applicant": frozenset({False, True}),
}

PORTAL_BOUNDARIES = {
    "action": frozenset(PORTAL_ACTIONS),
    "admin": frozenset({False, True}),
    "auditor": frozenset({False, True}),
    "leader": frozenset({False, True}),
    "target_owner": frozenset({False, True}),
    "other_owner": frozenset({False, True}),
    "scope": frozenset({False, True}),
    "publication": frozenset({False, True}),
}


def test_every_acceptance_condition_has_one_verification_class():
    """全REQ/ACを有限モデルか実装契約へ一意に分類し、対象と理由の欠落を拒否する。"""
    items = formalizations()
    expected = {
        f"{requirement.identifier}/{condition.key}"
        for requirement in REQUIREMENTS
        for condition in requirement.conditions
    }
    assert {item.identifier for item in items} == expected
    assert {item.kind for item in items} == set(VerificationKind)
    assert all(item.targets and item.reason for item in items)

    report = render_report(items)
    assert f"全{len(expected)}受入条件" in report
    assert all(identifier in report for identifier in expected)
    if destination := os.getenv("FORMAL_CLASSIFICATION_REPORT"):
        Path(destination).write_text(report, encoding="utf-8")


def test_invocation_reference_rule_covers_boundaries_and_isolates_environments():
    """商品呼出の全境界を許可・拒否に分類し、他環境の承認状態が結果を変えないことを確認する。"""
    rows = invocation_decisions()
    validate_decisions(rows, boundaries=BOUNDARIES, isolation=frozenset({"foreign_approved"}))
    assert len(rows) == 128
    assert sum(row.allowed for row in rows) == 12


def test_approval_reference_rule_rejects_self_early_join_and_foreign_progress():
    """承認の全到達状態で本人・早期合流を拒否し、別環境の進捗を参照しない。"""
    rows = approval_decisions()
    validate_decisions(
        rows,
        boundaries=APPROVAL_BOUNDARIES,
        isolation=frozenset({"environment", "foreign_completed"}),
    )
    assert len(rows) == 192
    assert sum(row.allowed for row in rows) == 28
    assert not any(row.allowed for row in rows if row.value("applicant"))
    assert all(
        row.allowed
        == (
            row.value("first")
            and (row.value("second") or not row.value("required"))
            and not row.value("finished")
            and not row.value("applicant")
        )
        for row in rows
        if row.value("node") == 2
    )

    initial = ApprovalState(required=True)
    assert approval_transition(initial, 2, self_decision=False) == initial
    assert approval_transition(initial, 0, self_decision=True) == initial
    assert approval_allowed(initial, 0, self_decision=False)


def test_portal_reference_rule_covers_every_action_and_attribute_boundary():
    """ポータル9操作の全属性境界を独立規則で分類し、操作別の許可範囲を固定する。"""
    rows = portal_decisions()
    validate_decisions(rows, boundaries=PORTAL_BOUNDARIES, isolation=frozenset())
    assert len(rows) == 1152
    assert sum(row.allowed for row in rows) == 800
    assert {
        action: sum(row.allowed for row in rows if row.value("action") == action)
        for action in PORTAL_ACTIONS
    } == {
        "admin": 64,
        "asset_owner": 64,
        "audit": 112,
        "interest": 96,
        "manage_grants": 112,
        "member": 128,
        "provider": 96,
        "register": 64,
        "review_trial": 64,
    }
    assert not any(
        row.allowed
        for row in rows
        if row.value("action") in {"asset_owner", "register"}
        and row.value("other_owner")
        and not row.value("target_owner")
    )
    assert all(
        row.allowed == (row.value("admin") if row.value("publication") else row.value("target_owner"))
        for row in rows
        if row.value("action") == "review_trial"
    )


def test_requirement_quality_rejects_contradiction_missing_boundary_vacuity_and_interference():
    """矛盾・未分類境界・空虚な許可禁止・環境間干渉の各変異を区別して拒否する。"""
    rows = invocation_decisions()
    first = rows[0]
    with pytest.raises(ValueError, match="矛盾"):
        validate_decisions(
            (*rows, replace(first, allowed=not first.allowed)),
            boundaries=BOUNDARIES,
            isolation=frozenset({"foreign_approved"}),
        )
    with pytest.raises(ValueError, match="未分類"):
        validate_decisions(
            tuple(row for row in rows if row.value("environment") == "sandbox"),
            boundaries=BOUNDARIES,
            isolation=frozenset({"foreign_approved"}),
        )
    with pytest.raises(ValueError, match="空虚"):
        validate_decisions(
            tuple(replace(row, allowed=False) for row in rows),
            boundaries=BOUNDARIES,
            isolation=frozenset({"foreign_approved"}),
        )

    target = next(row for row in rows if row.value("foreign_approved") is True)
    changed = tuple(replace(row, allowed=not row.allowed) if row == target else row for row in rows)
    with pytest.raises(ValueError, match="干渉"):
        validate_decisions(
            changed,
            boundaries=BOUNDARIES,
            isolation=frozenset({"foreign_approved"}),
        )


def test_requirement_quality_rejects_empty_or_incomplete_classification():
    """到達可能な決定と受入条件の検証先がないモデルを合格にしない。"""
    with pytest.raises(ValueError, match="正常系"):
        validate_decisions((), boundaries=BOUNDARIES, isolation=frozenset())

    source = REQUIREMENTS[0]
    condition = source.conditions[0]
    incomplete = replace(condition, observations=())
    with pytest.raises(ValueError, match="固定ID・業務規則・検証先"):
        replace(source, conditions=(incomplete,))


def test_quality_counterexamples_cover_priority_domains():
    """利用権・承認・認可の確定違反を具体的な入力付きで生成する。"""
    findings = quality_counterexamples()
    assert [item.identifier for item in findings] == [
        "invocation.contradiction",
        "invocation.missing-environment",
        "invocation.vacuous-deny",
        "invocation.environment-interference",
        "invocation.ignores-stop",
        "approval.accepts-self",
        "portal.owner-reviews-publication",
    ]
    assert {item.domain for item in findings} == {"利用権", "承認", "ポータル認可"}
    assert all(item.counterexample and not item.decision_required for item in findings)

    report = render_quality_report(findings)
    assert "確定違反 7件、要件判断待ち 0件" in report
    assert "未知の業務目的が完全であることは保証しない" in report
    assert "受入条件 310件（有限状態モデル 108件、実装適合性 202件）" in report
    assert "名前付きケース 77件、47領域、503状態" in report
    assert all(item.identifier in report for item in findings)
    if destination := os.getenv("FORMAL_QUALITY_REPORT"):
        Path(destination).write_text(report, encoding="utf-8")


def test_quality_scope_covers_every_acceptance_condition_and_formal_domain():
    """全受入条件と形式ケースを双方向に照合し、未接続や不完全な操作列を拒否する。"""
    items = formalizations()
    scope = quality_scope(items)
    assert (
        scope.acceptance_conditions,
        scope.finite_conditions,
        scope.executable_conditions,
        scope.formal_references,
        scope.formal_cases,
        scope.formal_domains,
        scope.formal_states,
    ) == (310, 108, 202, 124, 77, 47, 503)
    assert all(row.conditions and row.cases and row.states >= 2 for row in scope.domains)
    pages = next(item for item in items if item.identifier == "REQ-038/AC-05")
    assert pages.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(pages.targets) == {
        "test_catalog_release_history_keeps_current_conditions",
        "test_catalog_offer_preview_keeps_comparison",
        "test_product_detail_links_to_application",
        "test_listing_loads_appropriate_details",
        "test_resize_keeps_keyboard_position",
    }
    department = next(item for item in items if item.identifier == "REQ-005/AC-02")
    assert department.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(department.targets) == {
        "test_department_leader_scope_and_utc_trend",
        "test_department_trend_checks_complete_ordered_utc_hours",
        "test_department_trend_distinguishes_unavailable_and_records",
        "test_department_scope_counts_only_direct_known_members",
        "test_department_trend_keeps_current_scope_when_read_fails",
    }
    investigation = next(item for item in items if item.identifier == "REQ-028/AC-05")
    assert investigation.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert investigation.targets == (
        "test_dashboard_project_investigation",
        "test_dashboard_follows_selected_failure_to_personal_log",
        "test_chapter08_opens_empty_production_log_inquiry",
    )
    entitlements = next(item for item in items if item.identifier == "REQ-028/AC-06")
    assert entitlements.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(entitlements.targets) == {
        "test_active_entitlements_follow_current_project_and_person",
        "test_active_entitlements_follow_effective_lifecycle",
        "test_active_entitlements_ignores_unsupported_legacy_environment",
        "test_active_entitlements_intersects_scoped_operations_without_mixing_environments",
        "test_dashboard_active_entitlements",
    }
    limits = next(item for item in items if item.identifier == "REQ-043/AC-03")
    assert limits.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(limits.targets) == {
        "test_alert_windows_share_server_observation",
        "test_project_and_shared_limits_reserve_together",
        "test_reservation_retry_preserves_limits",
        "test_alert_period_and_history_reason",
        "test_log_limit_kind_only_on_personal_429",
        "test_alert_period_release_requires_an_enabled_reached_stop",
    }
    cancellation = next(item for item in items if item.identifier == "REQ-040/AC-05")
    assert cancellation.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert cancellation.targets == (
        "test_product_identifier_retry",
        "test_product_registration_cancel_restores_inventory",
    )
    inventory = next(item for item in items if item.identifier == "REQ-040/AC-06")
    assert inventory.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(inventory.targets) == {
        "test_inventory_detail_keeps_selected_results",
        "test_inventory_pair_requires_current_page_and_scope",
        "test_provider_edit_returns_to_selected_inventory_row",
    }

    cursor_focus = next(item for item in items if item.identifier == "REQ-063/AC-02")
    assert cursor_focus.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(cursor_focus.targets) == {
        "test_member_cursor_restores_row",
        "test_member_page_focuses_current_results",
        "test_member_cursor_retries_return_without_losing_row",
    }

    auth_progress = next(item for item in items if item.identifier == "REQ-025/AC-04")
    assert auth_progress.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(auth_progress.targets) == {
        "test_login_route_baseline",
        "test_login_progress_marks_current_step",
        "test_chapter01_signin_and_initial_password",
    }

    chat_index = next(item for item in items if item.identifier == "REQ-033/AC-05")
    assert chat_index.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert chat_index.targets == ("test_chat_conversation_index",)

    paired = next(item for item in items if item.identifier == "REQ-094/AC-11")
    assert paired.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert paired.targets == ("test_task_detail_keeps_paired_board",)

    inquiry_title = next(item for item in items if item.identifier == "REQ-035/AC-02")
    assert inquiry_title.kind == VerificationKind.FINITE_MODEL
    assert inquiry_title.targets == ("inquirytitle.optionalTitleTest",)

    for identity, case in (
        ("REQ-002/AC-02", "intermediatereview.reviewSnapshotTest"),
        ("REQ-056/AC-07", "invocationspec.specHistoryTest"),
    ):
        item = next(item for item in items if item.identifier == identity)
        assert item.kind == VerificationKind.FINITE_MODEL
        assert case in item.targets

    added = {
        "REQ-028/AC-07",
        "REQ-032/AC-03",
        "REQ-052/AC-02",
        "REQ-067/AC-03",
        "REQ-070/AC-03",
    }
    assert added <= {
        item.identifier
        for item in items
        if item.kind == VerificationKind.EXECUTABLE_CONTRACT and item.targets
    }

    receipt = next(item for item in items if item.identifier == "REQ-065/AC-05")
    assert receipt.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(receipt.targets) == {
        "test_first_publication_shows_verified_receipt",
        "test_receipt_starts_only_for_initial_selected_review",
        "test_receipt_requires_correlated_publish_and_readback",
        "test_decision_records_only_the_post_response_trace",
        "test_return_to_board_shows_receipt_once_to_original_session",
    }

    audit_pair = next(item for item in items if item.identifier == "REQ-056/AC-05")
    assert audit_pair.kind == VerificationKind.EXECUTABLE_CONTRACT
    assert set(audit_pair.targets) == {
        "test_audit_detail_keeps_paired_history",
        "test_audit_list_retries_return",
        "test_audit_pair_uses_only_the_selected_page",
        "test_audit_pair_ignores_old_detail_and_replaced_list",
    }

    first_case = next(iter(CASES))
    without_case = {name: states for name, states in CASES.items() if name != first_case}
    with pytest.raises(ValueError, match="名前付き形式ケース"):
        quality_scope(items, without_case)

    orphan = {**CASES, "unowned.missingTest": list(CASES[first_case][:2])}
    with pytest.raises(ValueError, match="未接続の形式ケース"):
        quality_scope(items, orphan)

    short = {**CASES, first_case: CASES[first_case][:1]}
    with pytest.raises(ValueError, match="初期状態と操作後状態"):
        quality_scope(items, short)

    executable_index = next(
        index for index, item in enumerate(items) if item.kind == VerificationKind.EXECUTABLE_CONTRACT
    )
    incomplete = list(items)
    incomplete[executable_index] = replace(incomplete[executable_index], targets=())
    with pytest.raises(ValueError, match="実装適合性の検証先"):
        quality_scope(incomplete)
