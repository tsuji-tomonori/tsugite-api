"""業務目的から受入条件と観測結果までの追跡を検査する。"""

import os
from pathlib import Path

import yaml

from packages.tools.design.business_traceability import (
    TraceVerdict,
    purpose_scope,
    render_scope,
    trace_requirement,
)
from packages.tools.design.requirement_model import REQUIREMENTS


def _requirement(identifier):
    return next(item for item in REQUIREMENTS if item.identifier == identifier)


def _successful_results(requirement):
    results = {}
    for condition in requirement.conditions:
        for observation in condition.observations:
            for target in observation.targets:
                suffix = f"[{target}]" if observation.method == "Quint" else ""
                results[f"tests/{requirement.identifier}/{target}::{target}{suffix}"] = {"成功"}
    return results


def test_business_purpose_scope_covers_all_requirements_and_conditions():
    """全要件の関係者・目的・成功条件をレビュー対象にし、運用判断待ちを分ける。"""
    scope = purpose_scope()
    assert (
        scope.requirements,
        scope.conditions,
        scope.confirmed,
        scope.waiting,
        scope.not_applicable,
        scope.operational_waiting,
    ) == (98, 301, 98, 0, 0, 2)
    assert {trace.requirement.identifier for trace in scope.traces} == {
        item.identifier for item in REQUIREMENTS
    }
    assert all(
        trace.stakeholder and trace.outcome and trace.requirement.purpose for trace in scope.traces
    )

    report = render_scope(scope)
    assert "対象 98要件・301受入条件" in report
    assert "確認済み 98件、判断待ち 0件、適用外 0件" in report
    assert "運用実績の判断待ち 2条件" in report
    dashboard = next(trace for trace in scope.traces if trace.requirement.identifier == "REQ-028")
    investigation = next(row for row in dashboard.conditions if row.condition.key == "AC-05")
    assert {
        target
        for observation in investigation.observations
        for target in observation.observation.targets
    } == {
        "test_dashboard_project_investigation",
        "test_dashboard_follows_selected_failure_to_personal_log",
        "test_chapter08_opens_empty_production_log_inquiry",
    }
    active_entitlements = next(row for row in dashboard.conditions if row.condition.key == "AC-06")
    assert {
        target
        for observation in active_entitlements.observations
        for target in observation.observation.targets
    } == {
        "test_active_entitlements_follow_current_project_and_person",
        "test_active_entitlements_follow_effective_lifecycle",
        "test_active_entitlements_ignores_unsupported_legacy_environment",
        "test_active_entitlements_intersects_scoped_operations_without_mixing_environments",
        "test_dashboard_active_entitlements",
    }
    alerts = next(trace for trace in scope.traces if trace.requirement.identifier == "REQ-043")
    period = next(row for row in alerts.conditions if row.condition.key == "AC-03")
    assert {
        target for observation in period.observations for target in observation.observation.targets
    } == {
        "test_alert_windows_share_server_observation",
        "test_project_and_shared_limits_reserve_together",
        "test_reservation_retry_preserves_limits",
        "test_alert_period_and_history_reason",
        "test_log_limit_kind_only_on_personal_429",
        "test_alert_period_release_requires_an_enabled_reached_stop",
    }
    registration = next(trace for trace in scope.traces if trace.requirement.identifier == "REQ-040")
    cancellation = next(row for row in registration.conditions if row.condition.key == "AC-05")
    assert any(
        "test_product_registration_cancel_restores_inventory" in target
        for observation in cancellation.observations
        for target in observation.observation.targets
    )
    inventory = next(row for row in registration.conditions if row.condition.key == "AC-06")
    assert {
        target for observation in inventory.observations for target in observation.observation.targets
    } == {
        "test_inventory_detail_keeps_selected_results",
        "test_inventory_pair_requires_current_page_and_scope",
        "test_provider_edit_returns_to_selected_inventory_row",
    }
    board = next(trace for trace in scope.traces if trace.requirement.identifier == "REQ-094")
    paired = next(row for row in board.conditions if row.condition.key == "AC-11")
    assert {
        target for observation in paired.observations for target in observation.observation.targets
    } == {"test_task_detail_keeps_paired_board"}
    publication = next(trace for trace in scope.traces if trace.requirement.identifier == "REQ-065")
    receipt = next(row for row in publication.conditions if row.condition.key == "AC-05")
    assert {
        target for observation in receipt.observations for target in observation.observation.targets
    } == {
        "test_first_publication_shows_verified_receipt",
        "test_receipt_starts_only_for_initial_selected_review",
        "test_receipt_requires_correlated_publish_and_readback",
        "test_decision_records_only_the_post_response_trace",
        "test_return_to_board_shows_receipt_once_to_original_session",
    }
    added = {
        ("REQ-028", "AC-07"),
        ("REQ-032", "AC-03"),
        ("REQ-052", "AC-02"),
        ("REQ-035", "AC-02"),
        ("REQ-067", "AC-03"),
        ("REQ-056", "AC-07"),
        ("REQ-002", "AC-02"),
        ("REQ-070", "AC-03"),
    }
    observed = {
        (trace.requirement.identifier, row.condition.key)
        for trace in scope.traces
        for row in trace.conditions
        if row.observations
    }
    assert added <= observed
    audit = next(trace for trace in scope.traces if trace.requirement.identifier == "REQ-056")
    audit_pair = next(row for row in audit.conditions if row.condition.key == "AC-05")
    assert {
        target for observation in audit_pair.observations for target in observation.observation.targets
    } == {
        "test_audit_detail_keeps_paired_history",
        "test_audit_list_retries_return",
        "test_audit_pair_uses_only_the_selected_page",
        "test_audit_pair_ignores_old_detail_and_replaced_list",
    }
    assert all(key in report for key in ("REQ-021", "REQ-033", "REQ-056", "REQ-091"))
    if destination := os.getenv("BUSINESS_TRACEABILITY_REPORT"):
        Path(destination).write_text(report, encoding="utf-8")


def test_trace_rejects_unrelated_missing_and_pending_evidence():
    """無関係・欠測・対象外・運用判断待ちを成功した業務目的として集計しない。"""
    positive = _requirement("REQ-056")
    results = _successful_results(positive)
    assert trace_requirement(positive, results).verdict == TraceVerdict.CONFIRMED

    first = next(iter(results))
    missing = dict(results)
    del missing[first]
    assert trace_requirement(positive, missing).verdict == TraceVerdict.INCOMPLETE
    assert (
        trace_requirement(positive, {"tests/other.py::test_unrelated": {"成功"}}).verdict
        == TraceVerdict.INCOMPLETE
    )

    outside = {node: {"対象外"} for node in results}
    trace = trace_requirement(positive, outside)
    assert trace.verdict == TraceVerdict.NOT_APPLICABLE
    assert all(
        "実行計画の対象外" in row.reason
        for condition in trace.conditions
        for row in condition.observations
    )

    operational = _requirement("REQ-091")
    operational_trace = trace_requirement(operational, _successful_results(operational))
    assert operational_trace.verdict == TraceVerdict.WAITING
    assert (
        next(
            row.verdict
            for condition in operational_trace.conditions
            if condition.condition.key == "AC-10"
            for row in condition.observations
        )
        == TraceVerdict.WAITING
    )


def test_improved_requirements_keep_actor_purpose_scope_and_observation():
    """正例と改善対象で、関係者・目的・検証範囲・観測結果を同じ形式で示す。"""
    traces = {
        identifier: trace_requirement(
            _requirement(identifier), _successful_results(_requirement(identifier))
        )
        for identifier in ("REQ-021", "REQ-033", "REQ-056", "REQ-091")
    }
    assert traces["REQ-056"].stakeholder == "監査担当"
    assert traces["REQ-091"].stakeholder == "運用担当者"
    assert all(trace.requirement.purpose and trace.conditions for trace in traces.values())
    assert all(
        observation.nodes
        for trace in traces.values()
        for condition in trace.conditions
        for observation in condition.observations
    )
    assert traces["REQ-021"].verdict == traces["REQ-033"].verdict == TraceVerdict.CONFIRMED
    assert traces["REQ-091"].verdict == TraceVerdict.WAITING


def test_business_traceability_is_published_with_requirement_evidence():
    """同じコミットの全要件追跡表を要件別証跡と一緒に公開する。"""
    root = Path(__file__).resolve().parents[3]
    workflow = yaml.safe_load((root / ".github/workflows/check.yml").read_text(encoding="utf-8"))
    jobs = workflow["jobs"]
    aggregate = jobs["test"]
    commands = "\n".join(step.get("run", "") for step in aggregate["steps"])
    assert (
        'cp "$RUNNER_TEMP/formal-verification/artifacts/formal/business-traceability.md" artifacts/formal/'
        in commands
    )
    assert "cp artifacts/formal/business-traceability.md evidence/business-traceability.md" in commands
    upload = next(
        step["with"]["path"]
        for step in aggregate["steps"]
        if step.get("with", {}).get("name") == "requirement-evidence"
    )
    assert "evidence/business-traceability.md" in upload.splitlines()
