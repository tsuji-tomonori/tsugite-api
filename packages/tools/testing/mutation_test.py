"""代表的な回帰を注入し、ローカルの単体テストが検出するか確かめる。"""

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Mutation:
    layer: str
    name: str
    source: str
    before: str
    after: str
    test: str


MUTATIONS = (
    Mutation(
        "deployed-board",
        "配備後の失敗位置に例外本文を追加する",
        "tests/e2e/deployed/conftest.py",
        "{item.path.name}:{entry.lineno + 1}",
        "{item.path.name}:{entry.lineno + 1} {call.excinfo.value}",
        "packages/tools/tests/test_deployed_account.py::test_deployed_failure_reports_only_source_location",
    ),
    Mutation(
        "deployed-board",
        "確認待ちの最終ページを最初のページに戻す",
        "packages/frontend/src/web_app/actions/task_board.py",
        'await fetch_board({**offsets, "awaiting": last})',
        'await fetch_board({**offsets, "awaiting": 0})',
        "packages/frontend/tests/test_task_board.py::test_awaiting_page_disappears_during_refresh",
    ),
    Mutation(
        "manual-e2e",
        "手順に別の画面のボタン名を案内する",
        "packages/frontend/src/web_app/content/guide_content.py",
        "［参照だけを選ぶ］を押し",
        "［ルールを保存］を押し",
        "tests/architecture/frontend/test_guide_wording.py::test_all_guide_references_match_their_screens",
    ),
    Mutation(
        "manual-e2e",
        "承認時に取下げ理由を案内する",
        "packages/frontend/src/web_app/content/guide_content.py",
        "［{APPROVE.reason}］を入力します。",
        "［{WITHDRAW.reason}］を入力します。",
        "tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis",
    ),
    Mutation(
        "manual-e2e",
        "取消理由の入力を省いて案内する",
        "packages/frontend/src/web_app/content/guide_content.py",
        "［利用中］の行で［{REVOKE.reason}］を入力し、",
        "［利用中］の行で",
        "tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis",
    ),
    Mutation(
        "manual-e2e",
        "下書きに戻った場合に公開中の保存結果を案内する",
        "packages/frontend/src/web_app/content/guide_content.py",
        "下書きに戻った場合は［{DRAFT_SAVED}］",
        "下書きに戻った場合は［{PUBLISHED_SAVED}］",
        "tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis",
    ),
    Mutation(
        "manual-e2e",
        "集計と一覧をUTC表示として案内する",
        "packages/frontend/src/web_app/content/guide_content.py",
        "集計とログ一覧は{DEVICE_TIME}",
        "集計とログ一覧はUTC",
        "tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis",
    ),
    Mutation(
        "manual-e2e",
        "業務操作履歴をUTC表示として案内する",
        "packages/frontend/src/web_app/content/guide_content.py",
        "一覧の記録時刻（{DEVICE_TIME}）",
        "一覧の記録時刻（UTC）",
        "tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis",
    ),
    Mutation(
        "manual-e2e",
        "業務操作の追試がスキップされても成功に数える",
        "tests/architecture/frontend/test_guide_coverage.py",
        '("skipped", "failure", "error")',
        '("failure", "error")',
        "tests/architecture/frontend/test_guide_coverage.py::test_incomplete_guide_evidence_is_rejected",
    ),
    Mutation(
        "frontend",
        "手順に対応する操作対象の赤枠を取り除く",
        "packages/frontend/src/web_app/components/guide_preview.py",
        'node.attrs["data-guide-target"] = matched',
        'node.attrs["data-guide-other"] = matched',
        "packages/frontend/tests/test_required_guide.py::test_every_guide_has_an_inert_example_and_ordered_steps",
    ),
    Mutation(
        "preflight",
        "利用条件の変更で他環境の利用権も終了件数に含める",
        "packages/backend/src/app/apis/catalog/register.py",
        "if structural or env in changed:",
        "if True:",
        "packages/backend/tests/test_preflight.py::test_preview_listing_change",
    ),
    Mutation(
        "preflight",
        "承認試行で申請本人を候補から除く判定を外す",
        "packages/backend/src/app/apis/catalog/flow_trial.py",
        "if s != data.applicant",
        "if True",
        "packages/backend/tests/test_preflight.py::test_trial_review_flow",
    ),
    Mutation(
        "backend",
        "従来キーの画面選択でセッション照合を省く",
        "packages/backend/src/app/apis/governance/keys.py",
        "        require_binding(request, credentials.credentials)",
        "        pass",
        "packages/backend/tests/test_auth.py::test_browser_selected_legacy_key",
    ),
    Mutation(
        "frontend",
        "本人の管理者権限を剥奪した後も管理画面に残す",
        "packages/frontend/src/web_app/actions/members.py",
        '    if not grant and row["subject"] == ctx["me"]["subject"]:',
        "    if False:",
        "packages/frontend/tests/test_portal_access_boundaries.py::test_admin_role_changes_respect_confirmation_and_actor",
    ),
    Mutation(
        "backend",
        "画面操作でブラウザーセッションの照合を省く",
        "packages/backend/src/app/core/auth.py",
        "        require_binding(request, credentials.credentials)",
        "        pass",
        "packages/backend/tests/test_auth.py::test_browser_session_lifecycle",
    ),
    Mutation(
        "frontend",
        "現在地と目的別リンクを二段に折り返す",
        "packages/frontend/public/ui.css",
        ".console-tools > * { flex: none; }",
        ".console-tools { flex-wrap: wrap; }",
        "tests/e2e/browser/test_layout.py::test_project_header_scroll",
    ),
    Mutation(
        "table-spacing",
        "共通の表の上下余白を取り除く",
        "packages/frontend/src/web_app/components/list_layout.css",
        ".resource-table, .table-scroll { margin-block: 8px; }",
        ".resource-table, .table-scroll { margin-block: 0; }",
        "tests/architecture/frontend/test_frontend_screens.py::test_table_containers_provide_shared_block_spacing",
    ),
    Mutation(
        "table-spacing",
        "表と操作の最小余白を通常の操作同士と同じ値に下げる",
        "tests/e2e/browser/test_layout.py",
        "let minimum = table ? 8 : 4;",
        "let minimum = 4;",
        "tests/e2e/browser/test_layout.py::test_table_action_clearance",
    ),
    Mutation(
        "managed-grants",
        "所属するだけでプロジェクトの利用権を取り消せる",
        "packages/backend/src/app/apis/catalog/managed_grants.py",
        "actor.leads & ancestry(tree, [key])",
        "(actor.leads | actor.projects) & ancestry(tree, [key])",
        "packages/backend/tests/test_quint_grant_management.py::test_managed_grants",
    ),
    Mutation(
        "tag-preview",
        "プレビューから入力中の用途と説明を除外する",
        "packages/backend/src/app/apis/catalog/register.py",
        "classify(data.name, data.summary, spec, tag_dictionary(db).definitions)",
        'classify(data.name, "", spec, tag_dictionary(db).definitions)',
        "packages/backend/tests/test_catalog_tags.py::test_tag_preview",
    ),
    Mutation(
        "definition-storage",
        "不適合な入力例でも商品を保存する",
        "packages/backend/src/app/core/spec_validation.py",
        "        check_examples(spec)",
        "        pass",
        "packages/backend/tests/test_quint_definition.py::test_definition_save",
    ),
    Mutation(
        "definition-storage",
        "登録した仕様をJSONで保存する",
        "packages/backend/src/app/core/spec_validation.py",
        "        yaml_text = dump_spec(spec)",
        "        yaml_text = json.dumps(spec)",
        "packages/backend/tests/test_quint_definition.py::test_definition_save",
    ),
    Mutation(
        "product-tags",
        "管理者が禁止した未登録タグを保存する",
        "packages/backend/src/app/core/product_tags.py",
        "if unknown and not policy.allow_custom:",
        "if False:",
        "packages/backend/tests/test_quint_product_tags.py::test_publication_tag_search",
    ),
    Mutation(
        "catalog-interest",
        "一般のプロジェクトメンバーにも検索明細を公開する",
        "packages/backend/src/app/core/catalog_activity.py",
        "allowed = key in actor.leads",
        "allowed = key in actor.projects",
        "packages/backend/tests/test_quint_interest.py::test_product_interest",
    ),
    Mutation(
        "product-description",
        "表の見出しを通常のセルに変える",
        "packages/frontend/src/web_app/components/product_description.py",
        'tag = "th" if attrs["head"] else "td"',
        'tag = "td"',
        "packages/frontend/tests/test_product_description.py::test_description_uses_text_nodes",
    ),
    Mutation(
        "definition-preview",
        "古いファイルの検証結果で新しい入力を上書きする",
        "packages/frontend/src/web_app/actions/definition_preview.py",
        "result = await products.preview_definition(source, json_file)\n            if revision != self.revision or not field.isConnected:",
        "result = await products.preview_definition(source, json_file)\n            if not field.isConnected:",
        "packages/frontend/tests/test_definition_editor.py::test_definition_editor_uses_latest_input",
    ),
    Mutation(
        "definition-preview",
        "構文だけでスキーマ違反の定義を受理する",
        "packages/backend/src/app/core/spec_validation.py",
        "        check_schema(spec)",
        "        pass",
        "packages/backend/tests/test_definition_preview.py::test_definition_preview",
    ),
    Mutation(
        "session-logs",
        "セッションの代わりに更新ごとのトークン識別子を優先する",
        "packages/logging/src/tsugite_logging/__init__.py",
        'claims.get("origin_jti") or claims.get("jti")',
        'claims.get("jti") or claims.get("origin_jti")',
        "packages/backend/tests/test_auth.py::test_verified_session_logs_survive_refresh",
    ),
    Mutation(
        "public-url",
        "複数の名前解決結果に内部IPが混在しても転送する",
        "packages/backend/src/app/integrations/upstream.py",
        "all(public_ip(address) for address in addresses)",
        "any(public_ip(address) for address in addresses)",
        "packages/backend/tests/test_quint_public_targets.py::test_public_destination",
    ),
    Mutation(
        "product-tags",
        "公開時の自動タグを再計算しない",
        "packages/backend/src/app/core/product_tags.py",
        "if not asset.auto_classified and asset_tags(asset):",
        "if asset_tags(asset):",
        "packages/backend/tests/test_quint_product_tags.py::test_publication_tag_search",
    ),
    Mutation(
        "lambda-alerts",
        "上限を超えた障害ログの後半を失う",
        "packages/infra/src/ops/notify.py",
        "offset = end",
        "offset = len(payload)",
        "packages/infra/tests/test_alerts.py::test_alert_batch_email",
    ),
    Mutation(
        "rollback",
        "移行関数を旧版に固定できてしまう",
        "packages/infra/src/components/releases.py",
        '(aliases.keys() - {"migration"})',
        "records.keys()",
        "packages/infra/tests/test_cdk_regression.py::test_rollback_alias_selects_one_published_version",
    ),
    Mutation(
        "recovery",
        "問い合わせ回答の版による排他制御を外す",
        "packages/database/src/tsugite_db/models/inquiries.py",
        '{"version_id_col": revision}',
        "{}",
        "tests/recovery/test_inquiries.py::test_concurrent_replies[different]",
    ),
    Mutation(
        "recovery",
        "確定した問い合わせにも回答を書き込む",
        "packages/backend/src/app/apis/inquiries.py",
        "if row.answer is not None:",
        "if False:",
        "tests/recovery/test_inquiries.py::test_concurrent_replies[different]",
    ),
    Mutation(
        "recovery",
        "ボードの二列を独立した時点で読み取る",
        "packages/backend/src/app/apis/inquiries.py",
        "db.scalars(select(Inquiry).from_statement(ordered)).all()",
        "list(db.scalars(inquiry_page(actor, incoming, False, open_offset))) + list(db.scalars(inquiry_page(actor, incoming, True, answered_offset)))",
        "tests/recovery/test_inquiries.py::test_board_snapshot",
    ),
    Mutation(
        "recovery",
        "期限を越えた計算結果を成功として確定する",
        "packages/backend/src/app/core/chat_jobs.py",
        'store(key, FAILED if job["deadline"] <= time() else result)',
        "store(key, result)",
        "tests/recovery/test_writes.py::test_deadline[unobserved]",
    ),
    Mutation(
        "recovery",
        "登録の再送で別の商品IDに仕様を書き込む",
        "packages/backend/src/app/apis/catalog/register.py",
        'uuid5(NAMESPACE_URL, f"tsugite:asset:{data.owner}/{data.slug}").hex',
        '__import__("uuid").uuid4().hex',
        "tests/recovery/test_writes.py::test_registration_retry",
    ),
    Mutation(
        "recovery",
        "同じ版への二つの利用承認を競合として検出しない",
        "packages/database/src/tsugite_db/models/access_rights.py",
        '{"version_id_col": revision}',
        "{}",
        "tests/recovery/test_writes.py::test_review_race[usage]",
    ),
    Mutation(
        "repository-layout",
        "通常の配置検査を常に通過させる",
        "tests/architecture/core/test_layout.py",
        "return any(path.full_match",
        "return True or any(path.full_match",
        "tests/architecture/core/test_layout.py::test_layout_rejects_misplaced_files",
    ),
    Mutation(
        "repository-layout",
        "再生成されたファイルだけを比較する",
        "tests/architecture/tools/test_generated_files.py",
        "actual.keys() | fresh.keys()",
        "fresh.keys()",
        "tests/architecture/tools/test_generated_files.py::test_generation_rejects_extra_missing_and_edited_files",
    ),
    Mutation(
        "repository-layout",
        "関連表の一意性を検査から外す",
        "tests/architecture/database/test_relational_design.py",
        "if grain := ROW_KEYS.get(table.name):",
        "if grain := set():",
        "tests/architecture/database/test_relational_design.py::test_relational_rules_detect_redundancy",
    ),
    Mutation(
        "repository-layout",
        "外部入出力を全レイヤーに許可する",
        "tests/architecture/core/dependencies.py",
        "if forbidden_adapter(module, imported):",
        "if False:",
        "tests/architecture/core/test_dependencies.py::test_io_adapters_stay_in_their_layer",
    ),
    Mutation(
        "database-indexes",
        "未審査の全件走査を検出対象から除く",
        "tests/support/index_plans.py",
        'yield f"未審査の走査: {detail} — {shape}"',
        "pass",
        "tests/architecture/database/test_table_contracts.py::test_query_plan_regressions",
    ),
    Mutation(
        "database-scale",
        "制限時間を超過した検索を合格にする",
        "tests/support/database_scale.py",
        "if measured > limit:",
        "if False:",
        "tests/architecture/database/test_table_contracts.py::test_database_scale_regressions",
    ),
    Mutation(
        "database-scale",
        "集計で認証拒否の件数を成功として数える",
        "packages/backend/src/app/apis/governance/observability.py",
        "status.in_((401, 403, 429))",
        "status == 200",
        "packages/backend/tests/test_governance.py::test_admin_metrics_across_pages",
    ),
    Mutation(
        "approval-flow",
        "先行段階が一つでも承認されれば合流先を開く",
        "packages/backend/src/app/core/review_flow.py",
        'ready = passed.issuperset(node["after"])',
        'ready = not node["after"] or bool(passed.intersection(node["after"]))',
        "packages/backend/tests/test_quint_approval_flow.py::test_parallel_review[approvalflow.joinTest]",
    ),
    Mutation(
        "action-spacing",
        "承認済み申請の操作から共通の余白を外す",
        "packages/frontend/src/web_app/components/requests.py",
        'with t.div(classes="btn-grouping"):\n                            btn("APIを開く"',
        'with t.div():\n                            btn("APIを開く"',
        "packages/frontend/tests/test_required_product_views.py::test_approved_request_links_to_client",
    ),
    Mutation(
        "task-board",
        "閲覧可能な共有問い合わせも対象外にする",
        "packages/backend/src/app/apis/tasks.py",
        "visible_inquiries(actor, actor.admin)",
        "visible_inquiries(actor, actor.admin).where(False)",
        "packages/backend/tests/test_task_links.py::test_shared_task_visibility",
    ),
    Mutation(
        "task-board",
        "指名されていない所属者の審査を許可する",
        "packages/backend/src/app/core/task_assignment.py",
        'if selected and selected["subject"] != actor.subject:',
        "if False:",
        "packages/backend/tests/test_quint_task_assignment.py::test_project_task_assignment",
    ),
    Mutation(
        "task-board",
        "運営の回答だけで確認待ちを完了にする",
        "packages/backend/src/app/apis/inquiries.py",
        "row.awaiting_confirmation = True",
        "row.awaiting_confirmation = False",
        "packages/backend/tests/test_quint_governance.py::test_private_inquiry_history",
    ),
    Mutation(
        "task-board",
        "回答の確定時に業務監査を記録しない",
        "packages/backend/src/app/apis/inquiries.py",
        'audit(db, actor, request, "inquiry.reply", "", row.id)',
        "pass",
        "packages/backend/tests/test_quint_governance.py::test_private_inquiry_history",
    ),
    Mutation(
        "task-board",
        "確認待ちの取得に完了列のページ位置を使う",
        "packages/backend/src/app/apis/inquiries.py",
        "offset(awaiting_offset or 0)",
        "offset(completed_offset or 0)",
        "packages/backend/tests/test_required_messages.py::test_confirmation_pages",
    ),
    Mutation(
        "task-board",
        "競合後の履歴復帰で更新結果の通知を破棄する",
        "packages/frontend/src/web_app/actions/task_board.py",
        'ctx["message"], ctx["error"] = notice',
        "pass",
        "packages/frontend/tests/test_task_board.py::test_conflict_notice_on_return",
    ),
    Mutation(
        "task-board",
        "復帰時にカードの画面内位置を補正しない",
        "packages/frontend/src/web_app/actions/task_board.py",
        "window.scrollBy(0, button.getBoundingClientRect().top - top)",
        "pass",
        "packages/frontend/tests/test_task_board.py::test_task_detail_history",
    ),
    Mutation(
        "task-board",
        "概要を選んでも詳細を開かない",
        "packages/frontend/src/web_app/actions/task_board.py",
        'board["selected"] = (detail, args)',
        "pass",
        "packages/frontend/tests/test_task_board.py::test_assigned_review_scope",
    ),
    Mutation(
        "task-board",
        "競合時に古いカードの再取得を省く",
        "packages/frontend/src/web_app/actions/task_board.py",
        "await fetch_board(offsets)",
        "pass",
        "packages/frontend/tests/test_task_board.py::test_conflict_refresh_and_retry",
    ),
    Mutation(
        "task-board",
        "完了した利用申請を要対応列に戻す",
        "packages/frontend/src/web_app/actions/task_board.py",
        'if row["status"] == "pending"',
        "if True",
        "packages/frontend/tests/test_task_board.py::test_task_board_scopes_and_pages",
    ),
    Mutation(
        "task-board",
        "自動承認を本人の手動審査に含める",
        "packages/backend/src/app/apis/governance/notifications.py",
        '~((Event.action == "approve") & automatic)',
        "True",
        "packages/backend/tests/test_quint_task_reviews.py::test_personal_review_history",
    ),
    Mutation(
        "evidence-publisher",
        "生成した証跡の認証情報を伏せずに保存する",
        "packages/tools/testing/requirement_evidence.py",
        "    mask_tree(output)",
        "    pass",
        "packages/tools/tests/test_requirement_evidence.py::test_evidence_masks_credentials",
    ),
    Mutation(
        "evidence-publisher",
        "既存成果物をマスクせずevidenceに保存する",
        "packages/tools/ci/publish_evidence.sh",
        '  python3 -m packages.tools.testing.evidence_mask "$snapshot"',
        "  true",
        "packages/tools/tests/test_publish_evidence.py::test_publish_each_merged_pull_once",
    ),
    Mutation(
        "evidence-publisher",
        "証跡のpushに標準トークンを渡す",
        ".github/workflows/evidence.yml",
        "token: ${{ steps.publisher.outputs.token }}",
        "token: ${{ github.token }}",
        "packages/tools/tests/test_publish_evidence.py::test_evidence_publish_credentials",
    ),
    Mutation(
        "mutation-scope",
        "変異定義だけの変更を全層に広げる",
        "packages/tools/testing/mutation_test.py",
        "\n    if old_runner != new_runner:\n",
        "\n    if True:\n",
        "packages/tools/tests/test_required_ci_mutation.py::test_catalogue_diff_selects_only_affected_layers",
    ),
    Mutation(
        "document-sources",
        "配備環境のシークレットを掲載しない",
        "packages/tools/design/entrypoints.py",
        "settings[kind].add(key)",
        'if kind != "secrets": settings[kind].add(key)',
        "tests/architecture/core/test_document_sources.py::test_published_entrypoints_match_sources",
    ),
    Mutation(
        "frontend",
        "標準項目を任意項目と表示する",
        "packages/frontend/src/web_app/components/metadata.py",
        't.span("標準項目", classes="metadata-badge")',
        't.span("任意項目", classes="metadata-badge")',
        "packages/frontend/tests/test_required_people_metadata.py::test_metadata_field_directory",
    ),
    Mutation(
        "frontend",
        "古い401応答で別のログインも破棄する",
        "packages/frontend/src/web_app/apis/client.py",
        'if result.status == 401 and token and store.getItem("access") == token:',
        "if result.status == 401:",
        "packages/frontend/tests/test_required_guide_client.py::test_late_unauthorized_response_preserves_new_login",
    ),
    Mutation(
        "acceptance-history",
        "同じテストを参照する最初の要件だけを検査する",
        "packages/tools/design/acceptance_history.py",
        "after.owners.get(node, set())):",
        "after.owners.get(node, set()))[:1]:",
        "packages/tools/tests/test_acceptance_history.py::test_history_requires_each_owning_requirement",
    ),
    Mutation(
        "acceptance-history",
        "要件から参照されていないE2Eを受け入れる",
        "packages/tools/design/acceptance_history.py",
        "if node.startswith(E2E) and node not in after.owners:",
        "if False:",
        "packages/tools/tests/test_acceptance_history.py::test_orphan_journey_cannot_pass_with_unrelated_requirement",
    ),
    Mutation(
        "naming",
        "標準名と別名の重複を許可する",
        "packages/tools/design/requirements.py",
        "if spelling in owners:",
        "if False:",
        "packages/tools/tests/test_requirements.py::test_vocabulary_rejects_ambiguous_or_missing_names",
    ),
    Mutation(
        "naming",
        "非同期関数を命名検査から外す",
        "tests/architecture/core/test_identifiers.py",
        "(ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)",
        "(ast.FunctionDef, ast.ClassDef)",
        "tests/architecture/core/test_identifiers.py::test_identifier_rules_detect_nested_and_async_declarations",
    ),
    Mutation(
        "formal-history",
        "参照モデルの変更に要件の履歴を求めない",
        "packages/tools/design/formal_changes.py",
        "    errors.extend(check_model_history(base, items))",
        "",
        "packages/tools/tests/test_formal_changes.py::test_model_change_requires_referencing_history",
    ),
    Mutation(
        "api-auth",
        "CDKの認証ハンドラーに存在しない関数を指定する",
        "packages/infra/src/components/runtime.py",
        '"api_auth.authorizer.handler"',
        '"api_auth.authorizer.missing"',
        "tests/architecture/api-auth/test_entrypoint.py::test_authorizer_handler_belongs_to_api_auth",
    ),
    Mutation(
        "lambda-release",
        "関数の旧版を削除して切り戻せなくする",
        "packages/infra/src/components/releases.py",
        "version.apply_removal_policy(RemovalPolicy.RETAIN)",
        "version.apply_removal_policy(RemovalPolicy.DESTROY)",
        "packages/infra/tests/test_cdk_regression.py::test_published_versions_follow_only_their_function_inputs",
    ),
    Mutation(
        "ci-release-gates",
        "HTTP契約の計測結果が欠落しても以前の結果を再利用する",
        "packages/tools/testing/http_contracts.py",
        "    report.unlink(missing_ok=True)\n",
        "",
        "packages/tools/tests/test_http_contracts.py::test_measurement_fails_if_the_current_report_is_absent",
    ),
    Mutation(
        "ci-release-gates",
        "HTTP契約検査の失敗を集約結果から除く",
        ".github/workflows/check.yml",
        '          test "$HTTP_CONTRACT_RESULT" = success\n',
        "",
        "tests/architecture/core/test_ci_scope.py::test_http_contract_failure_blocks_the_aggregate_job",
    ),
    Mutation(
        "ci-release-gates",
        "データベースの依存更新をレイヤー監査から除く",
        "packages/tools/ci/ci_scope.py",
        '{"packages/backend/pyproject.toml", "packages/database/pyproject.toml"}.intersection(paths)',
        '{"packages/backend/pyproject.toml"}.intersection(paths)',
        "packages/tools/tests/test_ci_scope.py::test_lambda_dependency_changes_select_the_audit",
    ),
    Mutation(
        "ci-release-gates",
        "最後のLambdaレイヤーを監査から除く",
        "packages/tools/ci/audit_infra.py",
        "in LAMBDA_LAYERS:",
        "in LAMBDA_LAYERS[:-1]:",
        "packages/tools/tests/test_required_delivery_operations.py::test_audits_all_packaged_lambda_dependencies",
    ),
    Mutation(
        "publish-evidence",
        "単親の統合コミットを証跡保存の候補から外す",
        "packages/tools/ci/publish_evidence.sh",
        "git rev-list --reverse --first-parent",
        "git rev-list --reverse --first-parent --merges",
        "packages/tools/tests/test_publish_evidence.py::test_publish_each_merged_pull_once",
    ),
    Mutation(
        "catalog-tags",
        "閲覧可能なタグを絞り込み候補から除く",
        "packages/frontend/src/web_app/components/catalog.py",
        'set(ctx["available_tags"])',
        "set()",
        "packages/frontend/tests/test_required_product_views.py::test_catalog_displays_matching_product",
    ),
    Mutation(
        "item-evidence",
        "観測結果のない成功ケースを受理する",
        "packages/tools/testing/requirement_evidence.py",
        'status == "成功" and not proven',
        'status == "成功" and False',
        "tests/architecture/tools/test_item_evidence.py::test_item_requires_observed_evidence",
    ),
    Mutation(
        "table-crud",
        "返すトークンはそのままに短期トークン表の保存期限だけを発行時刻より前にする",
        "packages/backend/src/app/apis/governance/credentials.py",
        "                refresh_at,\n                end,",
        "                refresh_at,\n                issued - 1,",
        "packages/backend/tests/test_credential_lifecycle.py::test_nested_token_lifetime",
    ),
    Mutation(
        "table-crud",
        "組織移管で使う短期トークン設定の行削除権限を落とす",
        "packages/backend/src/app/migrate.py",
        "GRANT DELETE ON access_rights, affiliations, alert_rules, credential_rules",
        "GRANT DELETE ON access_rights, affiliations, alert_rules",
        "packages/backend/tests/test_migrate.py::test_grants_public_tables_without_altering_the_schema",
    ),
    Mutation(
        "table-migration",
        "既存の認証情報の発行時刻を移行時に補填しない",
        "packages/database/migrations/versions/v005_credentials.py",
        "UPDATE api_keys SET created = :stamp WHERE created IS NULL",
        "UPDATE api_keys SET created = :stamp WHERE created IS NOT NULL",
        "packages/database/tests/test_table_migrations.py::test_each_revision_preserves_data_and_restores_schema",
    ),
    Mutation(
        "table-migration",
        "呼び出し名の一意制約を外す",
        "packages/database/migrations/versions/v010_asset_routes.py",
        'sa.Column("slug", sa.String(63), nullable=False, unique=True)',
        'sa.Column("slug", sa.String(63), nullable=False)',
        "packages/database/tests/test_table_migrations.py::test_migrated_tables_match_quint",
    ),
    Mutation(
        "operation-requirements",
        "二つ目の公開操作の要件が欠けても許可する",
        "packages/tools/design/operation_requirements.py",
        "missing = expected - covered",
        "missing = set() if covered else expected",
        "packages/tools/tests/test_operation_requirements.py::test_each_changed_operation_requires_its_acceptance",
    ),
    Mutation(
        "operation-requirements",
        "DB移行の変更を要件影響から外す",
        "packages/tools/design/requirements.py",
        '("packages/database/migrations/", "deploy/config/")',
        '("deploy/config/",)',
        "tests/architecture/core/test_requirement_maintenance.py::test_data_and_deployment_change_declares_impact",
    ),
    Mutation(
        "operation-requirements",
        "受入テストの必須条件が未収集でも合格とする",
        "packages/tools/testing/requirement_evidence.py",
        "if required_node not in observed_nodes:",
        "if False:",
        "packages/tools/tests/test_requirement_evidence.py::test_required_parameter_ids_survive_collection_changes",
    ),
    Mutation(
        "page-heading",
        "画面名から共通の余白を適用するクラスを外す",
        "packages/frontend/src/web_app/components/page_heading.py",
        't.div(classes="page-heading")',
        't.div(classes="heading")',
        "packages/frontend/tests/test_required_guide_navigation.py::test_header_and_current_page_for_an_authenticated_reader",
    ),
    Mutation(
        "request-progress",
        "利用申請の判断履歴を無視して常に最初の段階を現在地にする",
        "packages/frontend/src/web_app/components/request_progress.py",
        "current = len(decisions)",
        "current = 0",
        "packages/frontend/tests/test_required_product_views.py::test_applicant_sees_request_progress",
    ),
    Mutation(
        "publication-progress",
        "承認順の現在地を一段ずらして表示する",
        "packages/frontend/src/web_app/components/product_views.py",
        "if index == position:",
        "if index == position + 1:",
        "packages/frontend/tests/test_required_product_views.py::test_owner_sees_publication_progress",
    ),
    Mutation(
        "publication",
        "指定した順番を飛ばして管理者が公開を承認できる",
        "packages/backend/src/app/core/publication.py",
        'return actor.subject != pending["applicant"] and assigned(',
        'return actor.admin or actor.subject != pending["applicant"] and assigned(',
        "packages/backend/tests/test_quint_publication.py::test_publication_review",
    ),
    Mutation(
        "chat-wait",
        "回答待ちの表示からリングを外す",
        "packages/frontend/src/web_app/components/chat_views.py",
        'role="status", classes="chat-pending"',
        'role="status"',
        "packages/frontend/tests/test_required_guide_home.py::test_waiting_for_a_chat_answer_prevents_a_second_submission",
    ),
    Mutation(
        "chat-inquiry",
        "モデルが類似と判定した商品をすべて候補に戻す",
        "packages/agent/src/chat_retrieval.py",
        "if key in grounded][:3]",
        "if key in grounded or key in raw_semantic][:3]",
        "packages/backend/tests/test_chat_search.py::test_chat_does_not_promote_unrelated_sources",
    ),
    Mutation(
        "frontend",
        "最近使った商品の並び順を逆にする",
        "packages/frontend/src/web_app/components/request_history.py",
        "asset_links(recent, assets)",
        "asset_links(recent[::-1], assets)",
        "packages/frontend/tests/test_request_history.py::test_recent_and_favorite_links",
    ),
    Mutation(
        "frontend",
        "履歴を別の利用者にも表示する",
        "packages/frontend/src/web_app/runtime/request_history.py",
        'return "tsugite:" + str(ctx["me"]["subject"]) + ":" + kind',
        'return "tsugite:" + kind',
        "packages/frontend/tests/test_request_history.py::test_personal_history",
    ),
    Mutation(
        "frontend",
        "初期画面のメニュー名を旧名称に戻す",
        "packages/frontend/src/web_app/pages/home/__init__.py",
        'Screen("home", "チャット",',
        'Screen("home", "ホーム",',
        "packages/frontend/tests/test_screen_registry.py::test_existing_routes_and_role_menus",
    ),
    Mutation(
        "frontend",
        "応答待ちに閉じた検索候補を再表示する",
        "packages/frontend/src/web_app/components/header_search.py",
        "if revision != self.revision or not field.isConnected:\n            return\n        panel",
        "if not field.isConnected:\n            return\n        panel",
        "packages/frontend/tests/test_header_search.py::test_superseded_suggestions",
    ),
    Mutation(
        "catalog-sample",
        "配備サンプルを非公開で初期登録する",
        "packages/backend/src/app/migrate.py",
        "published=True,",
        "published=False,",
        "packages/backend/tests/test_migrate.py::test_catalog_sample_is_installed_once",
    ),
    Mutation(
        "deployed-e2e",
        "実環境でログインした利用者の識別子を照合しない",
        "tests/e2e/deployed/account.py",
        'and profile.get("subject") == subject',
        "and True",
        "packages/tools/tests/test_deployed_account.py::test_only_expected_consumer",
    ),
    Mutation(
        "admin-role",
        "最後の管理者の権限を剥奪できてしまう",
        "packages/backend/src/app/apis/governance/admin_roles.py",
        "if admins == {subject}:",
        "if not admins:",
        "packages/backend/tests/test_quint_administrators.py::test_admin_role_handover",
    ),
    Mutation(
        "formal",
        "Verifyで形式仕様の日本語文書の再生成チェックを省く",
        "tests/formal/check.sh",
        'python3 tests/formal/document.py --quint "$quint" --check\n',
        "",
        "tests/architecture/core/test_formal_contracts.py::test_verify_runs_models_and_replays",
    ),
    Mutation(
        "formal",
        "利用者別の禁止操作を許可する",
        "packages/backend/src/app/core/credential_policy.py",
        'if allowed is not None and operation not in allowed:\n        raise HTTPException(403, "この利用者',
        'if False:\n        raise HTTPException(403, "この利用者',
        "packages/backend/tests/test_quint_policy.py::test_operation_policy",
    ),
    Mutation(
        "formal",
        "本人限定の利用権を共有キーにも認める",
        "packages/backend/src/app/apis/gateway.py",
        "not actor.machine and not actor.key_shared:",
        "not actor.machine:",
        "packages/backend/tests/test_quint_policy.py::test_entitlement_policy",
    ),
    Mutation(
        "formal",
        "取消を実行しても利用権を承認済みに残す",
        "packages/backend/src/app/core/catalog.py",
        '"revoke": ("approved", "revoked")',
        '"revoke": ("approved", "approved")',
        "packages/backend/tests/test_quint_grants.py::test_grant_history",
    ),
    Mutation(
        "http-contract",
        "サーバー内部エラーの本文から必須のエラーコードを取り除く",
        "packages/backend/src/app/core/request_logs.py",
        '"error_code": "INTERNAL_ERROR", ',
        "",
        "packages/backend/tests/test_http_contract.py::test_catalog_search_failure",
    ),
    Mutation(
        "log-detail",
        "ログ詳細を高さ制限のあるスクロール枠に戻す",
        "packages/frontend/src/web_app/components/logs.py",
        'classes="box log-detail"',
        'classes="box table-scroll log-detail"',
        "packages/frontend/tests/test_required_people_logs.py::test_log_detail_navigation_and_actions",
    ),
    Mutation(
        "frontend",
        "curlのコピー完了からチェックマークを取り除く",
        "packages/frontend/src/web_app/components/api_docs.py",
        'notice.textContent = "✓ コピーしました"',
        'notice.textContent = "コピーしました"',
        "packages/frontend/tests/test_required_product_trial.py::test_api_docs_runs_and_copies_curl",
    ),
    Mutation(
        "frontend",
        "履歴保存をインラインに戻して実行ボタンと同じ行に流す",
        "packages/frontend/src/web_app/pages/api_detail/listing_detail.css",
        ".operation-console .scope-choice {\n  display: flex;",
        ".operation-console .scope-choice {\n  display: inline;",
        "tests/e2e/browser/test_api_docs.py::test_wrapped_history_label_keeps_action_rows",
    ),
    Mutation(
        "frontend",
        "編集画面だけAPI名の必須指定を外す",
        "packages/frontend/src/web_app/components/listing_editor.py",
        'field("API名", "name", text=item.get("name", ""))',
        'field("API名", "name", text=item.get("name", ""), required=not bool(item))',
        "packages/frontend/tests/test_input_labels.py::test_editor_required_labels[edit/stock]",
    ),
    Mutation(
        "frontend",
        "必須入力の記号をラベル末尾に移す",
        "packages/frontend/public/ui.css",
        "span:first-of-type::before",
        "span:first-of-type::after",
        "tests/e2e/browser/test_rendered_input_labels.py::test_required_label_colors",
    ),
    Mutation(
        "frontend",
        "待機アイコンをボタンの文字色から固定色に戻す",
        "packages/frontend/public/ui.css",
        "background-color: currentColor;",
        "background-color: gold;",
        "tests/e2e/browser/test_busy_icon.py::test_busy_icon_follows_button_color",
    ),
    Mutation(
        "frontend",
        "画面候補をAPIの応答前に開けなくする",
        "packages/frontend/src/web_app/components/header_search.py",
        "if screens:\n            panel.hidden = False",
        "if screens:\n            panel.hidden = True",
        "packages/frontend/tests/test_header_search.py::test_screen_shortcuts",
    ),
    Mutation(
        "frontend",
        "閉じた通知を再描画で復活させる",
        "packages/frontend/src/web_app/runtime/portal_shell.py",
        'ctx.update(message="", error=False)',
        "ctx.update(error=False)",
        "packages/frontend/tests/test_required_guide_navigation.py::test_dismiss_current_notice",
    ),
    Mutation(
        "frontend",
        "MFA登録時に設定コードを最初から開く",
        "packages/frontend/src/web_app/components/login_views.py",
        't.details(classes="auth-manual")',
        't.details(classes="auth-manual", open=True)',
        "packages/frontend/tests/test_required_guide_home.py::test_registration_qr_matches_manual_code",
    ),
    Mutation(
        "frontend",
        "認証情報の初期更新時刻を有効期間の5分前に固定する",
        "packages/frontend/src/web_app/components/credential_views.py",
        "default_ttl * 3 // 4",
        "default_ttl - 5",
        "packages/frontend/tests/test_required_people_credentials.py::test_credential_modes_and_validity",
    ),
    Mutation(
        "backend",
        "解除済みの所属を移管の競合に含める",
        "packages/backend/src/app/apis/governance/unit_lifecycle.py",
        "elif row.active and destination.active:",
        "elif row.active:",
        "packages/backend/tests/test_required_workspace.py::test_conflicting_transfer_keeps_both_projects",
    ),
    Mutation(
        "backend",
        "名簿の一時障害を予期しない障害として返す",
        "packages/backend/src/app/apis/governance/members.py",
        '503, "利用者を確認できませんでした。',
        '500, "利用者を確認できませんでした。',
        "packages/backend/tests/test_required_member_directory.py::test_directory_temporarily_unavailable",
    ),
    Mutation(
        "architecture",
        "分岐が未達でも行の合格だけで通す",
        "packages/tools/ci/unit_coverage.py",
        "passed &= meets",
        'passed &= meets or label == "branch"',
        "packages/tools/tests/test_unit_coverage.py::test_coverage_compares_exact_line_and_branch_counts",
    ),
    Mutation(
        "origin-boundary",
        "画面操作APIが入口の検証を省く",
        "packages/backend/src/app/core/request_logs.py",
        'if os.getenv("AWS_LAMBDA_FUNCTION_NAME") and not secrets.compare_digest(',
        "if False and not secrets.compare_digest(",
        "packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token",
    ),
    Mutation(
        "origin-boundary",
        "商品APIが入口の検証を省く",
        "packages/api-auth/src/api_auth/authorizer.py",
        'if not secrets.compare_digest(headers.get("x-tsugite-origin", ""), os.environ["ORIGIN_SECRET"]):',
        "if False:",
        "packages/backend/tests/test_gateway_event.py::test_gateway_authorizer_rechecks_each_invocation",
    ),
    Mutation(
        "origin-boundary",
        "配信元に送るヘッダーの名前を変更する",
        "packages/infra/src/components/delivery.py",
        'custom_headers={"X-Tsugite-Origin":',
        'custom_headers={"X-Other-Origin":',
        "packages/infra/tests/test_stack.py::test_access_boundaries",
    ),
    Mutation(
        "publication",
        "接続を確認する前に最終承認の記録を確定する",
        "packages/backend/src/app/apis/catalog/publish.py",
        "            probe(target)",
        "            db.commit()\n            probe(target)",
        "packages/backend/tests/test_quint_publication.py::test_publication_review[publication.retryTest]",
    ),
    Mutation(
        "quint-diff",
        "参照ケースの履歴が変わらなくても定義の差分を認める",
        "packages/tools/design/formal_changes.py",
        'if histories(base).get(ref) == histories("HEAD").get(ref):',
        "if False:",
        "packages/tools/tests/test_formal_changes.py::test_referenced_run_requires_a_changed_history",
    ),
    Mutation(
        "quint-diff",
        "他の形式モデルの差分を業務ルールの更新として認める",
        "packages/tools/design/formal_changes.py",
        'if (FORMAL / f"{domain}.qnt").as_posix() not in changed:\n            return False',
        'if (FORMAL / f"{domain}.qnt").as_posix() not in changed:\n            return True',
        "packages/tools/tests/test_formal_changes.py::test_business_policy_requires_its_quint_domain",
    ),
    Mutation(
        "quint-evidence",
        "バックエンド全体が対象外のときに形式ケースの再生結果を捨てる",
        "packages/tools/testing/requirement_evidence.py",
        "if not scheduled and not replay_required:",
        "if not scheduled:",
        "packages/tools/tests/test_requirement_evidence.py::test_requirement_uses_only_its_replay_case",
    ),
    Mutation(
        "requirements",
        "変更した要件の古い履歴を新しい変更理由として認める",
        "packages/tools/design/requirements.py",
        "line in added and re.fullmatch",
        "re.fullmatch",
        "tests/architecture/core/test_requirement_maintenance.py::test_changed_item_requires_new_reason",
    ),
    Mutation(
        "metadata",
        "兼務先の公開でリーダーの所属項目を照合しない",
        "packages/backend/src/app/core/workspace.py",
        'and relations.get(tree[row["unit_id"]]["kind"]) in supervised[row["subject"]]',
        'and tree[row["unit_id"]]["kind"] in relations',
        "packages/backend/tests/test_quint_metadataview.py::test_metadata_supervisor_visibility",
    ),
    Mutation(
        "metadata",
        "任意属性の役職を既存の自動承認条件に含める",
        "packages/backend/src/app/core/workspace.py",
        "if kind not in BUILTIN_FIELDS:\n            continue",
        "if kind not in BUILTIN_FIELDS:\n            titles.add(m.title)\n            continue",
        "packages/backend/tests/test_user_metadata.py::test_metadata_groups_and_visibility",
    ),
    Mutation(
        "database",
        "公開履歴テーブルのモデル登録を外す",
        "packages/database/src/tsugite_db/models/__init__.py",
        "from .spec_releases import SpecRelease as SpecRelease",
        "",
        "tests/architecture/database/test_persistence.py::test_model_files_match_registered_tables",
    ),
    Mutation(
        "generated-docs",
        "DB定義書がテーブルと異なる形式仕様を参照する",
        "packages/tools/design/generate.py",
        "tests/formal/tables/{physical}.qnt",
        "tests/formal/tables/other.qnt",
        "packages/tools/tests/test_design.py::test_database_definitions_link_each_table_model",
    ),
    Mutation(
        "generated-docs",
        "API一覧のリンクが操作別の設計書に届かない",
        "packages/tools/design/generate.py",
        'f"[{operation_label}]({filename})"',
        'f"[{operation_label}]({dest})"',
        "packages/tools/tests/test_design.py::test_all_routes_inputs_outputs_and_cleanup",
    ),
    Mutation(
        "frontend",
        "ページからPuePyを直接使う変更を見逃す",
        "tests/architecture/frontend/frontend_screens.py",
        'parts[0] in {"puepy", "js"}',
        'parts[0] in {"js"}',
        "tests/architecture/frontend/test_frontend_screens.py::test_components_cannot_import_pages_and_pages_cannot_define_widgets",
    ),
    Mutation(
        "frontend",
        "集計区間数に応じたグラフの最小幅を無効にする",
        "packages/frontend/src/web_app/components/activity_filters.py",
        'style=f"--buckets:{len(pts)}"',
        'style="--buckets:0"',
        "packages/frontend/tests/test_dashboard.py::test_dashboard_recovers_from_metrics_failure",
    ),
    Mutation(
        "member-profile",
        "招待時に氏名を省略できる",
        "packages/backend/src/app/schemas/members.py",
        "full_name: FullName",
        "full_name: FullName | None = None",
        "packages/backend/tests/test_member_profiles.py::test_invitation_requires_login_and_full_name",
    ),
    Mutation(
        "frontend",
        "編集画面を開くボタンを確定操作の配色にする",
        "packages/frontend/src/web_app/components/listing_detail.py",
        'go, "edit/" + a["id"], intent="view"',
        'go, "edit/" + a["id"], intent="execute"',
        "packages/frontend/tests/test_components.py::test_publication_button_intents",
    ),
    Mutation(
        "frontend",
        "一覧で氏名を表示名に置き換える",
        "packages/frontend/src/web_app/components/member_identity.py",
        'name = person.get("full_name")',
        'name = person.get("display_name")',
        "packages/frontend/tests/test_workspace_screens.py::test_direct_members_have_aligned_table_columns",
    ),
    Mutation(
        "member-profile",
        "氏名と表示名の更新で監査イベントを書き込まない",
        "packages/backend/src/app/apis/governance/profiles.py",
        'member_event(db, request, actor, action, subject, ", ".join(changes))',
        "pass",
        "packages/backend/tests/test_member_profiles.py::test_profile_edits_filter_directory_and_audit",
    ),
    Mutation(
        "member-profile",
        "所属一覧で名前と独立したメールアドレスを無視する",
        "packages/frontend/src/web_app/components/workspace_members.py",
        'email = person.get("email")',
        "email = None",
        "packages/frontend/tests/test_workspace_screens.py::test_direct_members_have_aligned_table_columns",
    ),
    Mutation(
        "audit-scope",
        "本人のアクセスログに同じプロジェクトの別人の呼び出しを含める",
        "packages/backend/src/app/apis/governance/observability.py",
        "return AccessLog.actor == actor.subject",
        "return AccessLog.project.in_(actor.projects)",
        "packages/backend/tests/test_org_access.py::test_access_log_scopes",
    ),
    Mutation(
        "backend",
        "移管元の識別子が組織一覧に復活する",
        "packages/backend/src/app/core/workspace.py",
        "return {k: v for k, v in base.items() if k not in retired_units(db)}",
        "return base",
        "packages/backend/tests/test_unit_lifecycle.py::test_project_transfer",
    ),
    Mutation(
        "frontend",
        "JSONスキーマの項目名を文字列値と同じ色にする",
        "packages/frontend/src/web_app/components/api_docs.py",
        'kind = "key"',
        'kind = "string"',
        "packages/frontend/tests/test_components.py::test_schema_block_preserves_json_tokens",
    ),
    Mutation(
        "frontend",
        "API Docsで同じ商品の個人認証情報を毎回発行する",
        "packages/frontend/src/web_app/components/api_docs.py",
        "if project not in keys:",
        "if True:",
        "packages/frontend/tests/test_api_client.py::"
        "test_trial_uses_approved_environments_and_reuses_personal_credential",
    ),
    Mutation(
        "frontend",
        "公開履歴の表で操作の変更を表示しない",
        "packages/frontend/src/web_app/components/product_views.py",
        "if row[key]",
        'if row[key] and key != "changed"',
        "packages/frontend/tests/test_components.py::test_publication_history_shows_release_changes",
    ),
    Mutation(
        "frontend",
        "利用状況に業務メニューを表示する",
        "packages/frontend/src/web_app/components/dashboard.py",
        '        btn("利用状況を再読み込み", load, intent="view")',
        '        btn("利用状況を再読み込み", load, intent="view")\n'
        '    with t.div(classes="box"):\n'
        '        t.h2("業務メニュー")\n'
        '        btn("APIを探す", go, "catalog", intent="view")',
        "packages/frontend/tests/test_dashboard.py::test_dashboard_recovers_from_metrics_failure",
    ),
    Mutation(
        "frontend",
        "同じ問い合わせを再送するときに受付番号を振り直す",
        "packages/frontend/src/web_app/apis/messages.py",
        'if state.get("draft") != question:',
        "if True:",
        "packages/frontend/tests/test_inquiry_form.py::test_retry_reuses_pending_inquiry_id",
    ),
    Mutation(
        "frontend",
        "管理者の通知先にプロジェクト名を表示しない",
        "packages/frontend/src/web_app/components/notifications.py",
        '[(p, names.get(p, p)) for p in me["known_projects"]]',
        '[(p, p) for p in me["known_projects"]]',
        "packages/frontend/tests/test_notification_recipients.py::"
        "test_notification_recipient_dropdown_uses_display_names",
    ),
    Mutation(
        "frontend",
        "提供者の通知先にプロジェクト名を表示しない",
        "packages/frontend/src/web_app/actions/management_targets.py",
        "r.get('project_label', r['project'])",
        "r['project']",
        "packages/frontend/tests/test_notification_recipients.py::"
        "test_notification_recipient_dropdown_uses_display_names",
    ),
    Mutation(
        "frontend",
        "ガイドの画面例を操作可能にする",
        "packages/frontend/src/web_app/components/guide_preview.py",
        'classes="guide-preview", inert=True',
        'classes="guide-preview", inert=False',
        "packages/frontend/tests/test_components.py::test_each_guide_renders_inert_example",
    ),
    Mutation(
        "access-log",
        "次ページ確認用の1件を一覧にも表示する",
        "packages/frontend/src/web_app/components/logs.py",
        "for row in rows[:PAGE_SIZE]:",
        "for row in rows:",
        "packages/frontend/tests/test_access_log_detail.py::test_log_page_shows_only_requested_rows",
    ),
    Mutation(
        "api-slug",
        "DBでAPI識別名の重複を許す",
        "packages/database/migrations/versions/v010_asset_routes.py",
        'sa.Column("slug", sa.String(63), nullable=False, unique=True)',
        'sa.Column("slug", sa.String(63), nullable=False)',
        "packages/database/tests/test_migrations.py::test_schema_matches_models_and_replays",
    ),
    Mutation(
        "api-slug",
        "呼び出し先のAPI識別名をUUIDに解決しない",
        "packages/backend/src/app/apis/gateway.py",
        "return record(db, asset_id or key)",
        "return record(db, key)",
        "packages/backend/tests/test_catalog.py::test_existing_api_keeps_grants_when_named",
    ),
    Mutation(
        "api-slug",
        "画面の呼び出しURLにAPI識別名を使わない",
        "packages/frontend/src/web_app/apis/client.py",
        '(asset.get("slug") or asset["id"], environment, project)',
        '(asset["id"], environment, project)',
        "packages/frontend/tests/test_components.py::test_invocation_path_uses_product_slug",
    ),
    Mutation(
        "completion",
        "取得済みのブランチルールが空のときも適用値を省略する",
        "packages/tools/design/completion.py",
        "if rules is None:",
        "if not rules:",
        "packages/tools/tests/test_completion.py::test_rule_changes_and_test_edits_reach_document",
    ),
    Mutation(
        "completion",
        "ワークフローの実行条件をすべてのPRとして掲載する",
        "packages/tools/design/completion.py",
        'conditions = [node["if"].value for node in (mapping(job), fields) if "if" in node]',
        "conditions = []",
        "packages/tools/tests/test_completion.py::test_workflow_comments_follow_steps",
    ),
    Mutation(
        "frontend",
        "キー選択時の呼び出しURLの送信先照合を省く",
        "packages/frontend/src/web_app/apis/manual.py",
        "not url.startswith(origin + prefix)",
        "False",
        "packages/frontend/tests/test_api_client.py::test_manual_key_checks_destination_before_exchange",
    ),
    Mutation(
        "frontend",
        "直接指定したURLにブラウザーの認証情報を送る",
        "packages/frontend/src/web_app/apis/manual.py",
        '"credentials": "omit"',
        '"credentials": "include"',
        "packages/frontend/tests/test_api_client.py::test_manual_request_uses_only_entered_headers",
    ),
    Mutation(
        "backend",
        "利用者のワークスペースに未所属のプロジェクトを含める",
        "packages/backend/src/app/apis/governance/directory.py",
        '"units": visible_units,',
        '"units": list(tree.values()),',
        "packages/backend/tests/test_org_access.py::test_workspace_project_visibility",
    ),
    Mutation(
        "frontend",
        "curlコマンドから本文を除く",
        "packages/frontend/src/web_app/components/api_docs.py",
        'if "body" in options:',
        "if False:",
        "packages/frontend/tests/test_components.py::test_curl_reuses_request_without_exposing_token",
    ),
    Mutation(
        "backend",
        "ポータルのログインだけで転送を許可する",
        "packages/backend/src/app/apis/gateway.py",
        "if not actor.key_id and not actor.machine:",
        "if False:",
        "packages/backend/tests/test_catalog.py::test_lifecycle",
    ),
    Mutation(
        "infra",
        "モデル関数のメモリを配備先の上限より大きくする",
        "packages/infra/src/components/chat.py",
        "memory_size=3008,",
        "memory_size=3072,",
        "packages/infra/tests/test_cost.py::test_chat_uses_separate_on_demand_python_functions",
    ),
    Mutation(
        "infra",
        "モデル関数の配備を待たずにDB移行を開始する",
        "packages/infra/src/stack.py",
        "schema.node.add_dependency(chat)",
        "pass",
        "packages/infra/tests/test_cdk_regression.py::test_schema_waits_for_chat_models",
    ),
    Mutation(
        "infra",
        "チャットのワーカー関数に同時実行枠を予約する",
        "packages/infra/src/components/chat.py",
        "timeout=Duration.seconds(145),",
        "timeout=Duration.seconds(145), reserved_concurrent_executions=4,",
        "packages/infra/tests/test_cost.py::test_chat_uses_separate_on_demand_python_functions",
    ),
    Mutation(
        "infra",
        "チャットのモデル関数に同時実行枠を予約する",
        "packages/infra/src/components/chat.py",
        "timeout=Duration.seconds(timeout),",
        "timeout=Duration.seconds(timeout), reserved_concurrent_executions=4,",
        "packages/infra/tests/test_cost.py::test_chat_uses_separate_on_demand_python_functions",
    ),
    Mutation(
        "ci-scope",
        "データベース変更時にAPIのテストを外す",
        "packages/tools/ci/ci_scope.py",
        'return {API_AUTH, DATABASE, AGENT, BACKEND, BROWSER, TOOLS, "types", "design", "aws"}',
        'return {API_AUTH, DATABASE, AGENT, BROWSER, TOOLS, "types", "design", "aws"}',
        "tests/architecture/core/test_ci_scope.py::test_workspace_dependency_changes_verify_consumers",
    ),
    Mutation(
        "ci-scope",
        "共有ガイド変更時に利用側のテストを外す",
        "packages/tools/ci/ci_scope.py",
        'return {AGENT, FRONTEND, BROWSER, BACKEND, "types"}',
        'return {FRONTEND, BROWSER, "types"}',
        "tests/architecture/core/test_ci_scope.py::test_imported_modules_verify_their_actual_consumers",
    ),
    Mutation(
        "ci-scope",
        "PRテンプレートを全検証の対象に戻す",
        "packages/tools/ci/ci_scope.py",
        '"deploy/", ".agents/", ".github/"',
        '"deploy/", ".agents/"',
        "tests/architecture/core/test_ci_scope.py::test_verify_skips_unrelated_packages_even_without_coverage",
    ),
    Mutation(
        "evidence",
        "実行結果のない要件を合格にする",
        "packages/tools/testing/requirement_evidence.py",
        'if not results:\n                statuses.append("未実行")',
        'if not results:\n                statuses.append("成功")',
        "packages/tools/tests/test_requirement_evidence.py::test_unexecuted_requirement_fails",
    ),
    Mutation(
        "evidence",
        "スキップを成功にする",
        "packages/tools/testing/requirement_evidence.py",
        '("skipped", "スキップ")',
        '("skipped", "成功")',
        "packages/tools/tests/test_requirement_evidence.py::test_skipped_requirement_fails",
    ),
    Mutation(
        "infra",
        "リソースの用途を空白にする",
        "packages/infra/src/components/ownership.py",
        "resource_description(relative_name, resource.cfn_resource_type)",
        '" "',
        "packages/infra/tests/test_cdk_regression.py::test_every_resource_has_description",
    ),
    Mutation(
        "infra-docs",
        "既存訳があっても全件を再翻訳する",
        "packages/tools/design/infra_schema.py",
        "missing = sorted(sentences - result.keys())",
        "missing = sorted(sentences)",
        "packages/tools/tests/test_infrastructure_docs.py::test_schema_translation_delta",
    ),
    Mutation(
        "infra-docs",
        "パラメーターシートから配列の添字を落とす",
        "packages/tools/design/infrastructure.py",
        'settings(f"{path}[{index}]", item)',
        "settings(path, item)",
        "packages/tools/tests/test_infrastructure_docs.py::test_component_parameter_sheet",
    ),
    Mutation(
        "infra-docs",
        "全体図の回答生成モデルをツール選択モデルに接続する",
        "packages/tools/design/architecture_overview.py",
        '("CHAT_GENERATE", "回答生成",',
        '("CHAT_TOOL", "回答生成",',
        "packages/tools/tests/test_architecture_overview.py::test_overview_tracks_deployed_routes_and_models",
    ),
    Mutation(
        "stock-lambda",
        "上限と一致する不良数の検品ロットを除外する",
        "packages/sample_api/src/sample_api/apis/receipt_inspections.py",
        "WHERE defect_count <= ?",
        "WHERE defect_count < ?",
        "packages/sample_api/tests/test_products.py::test_inspection_defect_threshold_includes_zero",
    ),
    Mutation(
        "stock-lambda",
        "存在しない商品を成功として返す",
        "packages/sample_api/src/sample_api/core/database.py",
        "raise HTTPException(404,",
        "raise HTTPException(200,",
        "packages/sample_api/tests/test_stock_lambda.py::test_stock_response[missing]",
    ),
    Mutation(
        "backend",
        "データ修正を要する障害を通常のサーバーエラーと記録する",
        "packages/logging/src/tsugite_logging/record.py",
        'level = "CRITICAL"',
        'level = "ERROR"',
        "packages/backend/tests/test_request_logs.py::test_http_log",
    ),
    Mutation(
        "frontend",
        "画面内の入力不備をサーバー障害として記録する",
        "packages/frontend/src/web_app/apis/client.py",
        "failed=not user_error",
        "failed=True",
        "packages/frontend/tests/test_screen_logs.py::test_screen_error_context",
    ),
    Mutation(
        "frontend",
        "ログ取得の失敗を記録済みと扱い、画面側の障害ログを失う",
        "packages/frontend/src/web_app/actions/logs.py",
        'raise ValueError("ログを取得できませんでした")',
        'raise client.ResponseError("ログを取得できませんでした")',
        "packages/frontend/tests/test_access_log_download.py::test_failed_log_download_reports_error",
    ),
    Mutation(
        "architecture",
        "公開画面の空の登録を許可する",
        "tests/architecture/frontend/frontend_screens.py",
        " or len(value.elts) != 1",
        "",
        "tests/architecture/frontend/test_frontend_screens.py::test_feature_requires_local_screen_declaration",
    ),
    Mutation(
        "architecture",
        "画面間の直接参照を許可する",
        "tests/architecture/frontend/frontend_screens.py",
        'if parts[0] == "pages":',
        'if parts[0] == "_unused":',
        "tests/architecture/frontend/test_frontend_screens.py::test_feature_cannot_depend_on_another_screen_or_the_shell",
    ),
    Mutation(
        "architecture",
        "共通レイアウトの画面分岐を見逃す",
        "tests/architecture/frontend/frontend_screens.py",
        'module in {"app", "runtime.portal_shell"}',
        'module == "app"',
        "tests/architecture/frontend/test_frontend_screens.py::test_shared_layout_delegates_route_dispatch",
    ),
    Mutation(
        "frontend",
        "モニタリングの所属メンバーを表として表示しない",
        "packages/frontend/src/web_app/components/workspace_monitor.py",
        'with t.table(aria_label="所属メンバー一覧"):',
        'with t.div(aria_label="所属メンバー一覧"):',
        "packages/frontend/tests/test_workspace_screens.py::test_project_monitor_shows_members_as_a_table",
    ),
    Mutation(
        "frontend",
        "部署一覧の次ページにも先頭の部署を表示する",
        "packages/frontend/src/web_app/components/workspace_views.py",
        "start = (number - 1) * PAGE_SIZE",
        "start = 0",
        "packages/frontend/tests/test_workspace_screens.py::test_directory_pages_filter_before_paginating",
    ),
    Mutation(
        "frontend",
        "直接所属のメールアドレス欄を空にする",
        "packages/frontend/src/web_app/components/workspace_members.py",
        't.td(email or "—")',
        't.td("—")',
        "packages/frontend/tests/test_workspace_screens.py::test_direct_members_have_aligned_table_columns",
    ),
    Mutation(
        "frontend",
        "画面を配布するときにサブディレクトリを省く",
        "packages/tools/packaging/build_frontend.py",
        'source.rglob("*.py")',
        'source.glob("*.py")',
        "packages/frontend/tests/test_screen_registry.py::test_new_screen_is_packaged_loaded_and_rendered",
    ),
    Mutation(
        "frontend",
        "同じルートを登録した画面で先に登録した画面を上書きする",
        "packages/frontend/src/web_app/routing/screen_registry.py",
        "if screen.path in by_path:",
        "if False:",
        "packages/frontend/tests/test_screen_registry.py::test_duplicate_screen_path_is_rejected",
    ),
    Mutation(
        "infra",
        "サンプル商品の転送先を提供元GatewayからLambda ARNへ戻す",
        "packages/infra/src/components/bindings.py",
        '"address": gateway.api_endpoint + "/" + environment,',
        '"address": sample.function_arn,',
        "packages/infra/tests/test_cdk_regression.py::test_sample_gateway_bindings",
    ),
    Mutation(
        "infra",
        "サンプルAPIを以前のPythonランタイムに戻す",
        "packages/infra/src/components/bindings.py",
        "runtime=EVENT_PYTHON,",
        "runtime=fn.Runtime.PYTHON_3_14,",
        "packages/infra/tests/test_cdk_regression.py::test_sample_functions_use_python_315",
    ),
    Mutation(
        "logging-layer",
        "サンプルAPIへの共通ログLayerの配布を外す",
        "packages/infra/src/components/bindings.py",
        "layers=[logging_layer],",
        "layers=[],",
        "packages/infra/tests/test_cdk_regression.py::test_published_versions_follow_only_their_function_inputs",
    ),
    Mutation(
        "model-layer",
        "判定モデルを専用Layerと異なるパスから読む",
        "packages/model/src/decision.py",
        'Path("/opt/models/decision")',
        'Path("/tmp/models/decision")',
        "packages/model/tests/test_model_workers.py::test_embedding_load_reuses_cpu_model_and_tokenizer",
    ),
    Mutation(
        "model-layer",
        "判定モデルの依存群をSDKだけに置き換える",
        "packages/tools/packaging/build_backend.py",
        '["--project", "packages/model/decision-model", "--no-dev"]',
        '["--package", "tsugite-model", "--no-dev"]',
        "packages/tools/tests/test_lambda_layer.py::test_each_lambda_layer_exports_its_locked_dependencies",
    ),
    Mutation(
        "architecture",
        "判定モデルが欠けた配布物を許可する",
        "tests/architecture/model/model_artifacts.py",
        '{"decision", "tool", "generate"} - manifest.keys()',
        '{"tool", "generate"} - manifest.keys()',
        "tests/architecture/core/test_rule_checks.py::test_model_distribution_requires_all_three_roles",
    ),
    Mutation(
        "architecture",
        "英訳が重複するモジュール説明を許可する",
        "tests/architecture/core/project.py",
        "len(module.body) > 1",
        "len(module.body) > 2",
        "tests/architecture/core/test_rule_checks.py::test_module_purpose_requires_one_japanese_docstring",
    ),
    Mutation(
        "architecture",
        "英語だけのテスト説明を許可する",
        "tests/architecture/core/case_text.py",
        " and bool(KANA.search(text))",
        "",
        "tests/architecture/core/test_rule_checks.py::test_case_explanation_requires_one_japanese_sentence",
    ),
    Mutation(
        "architecture",
        "層を越える依存をすべて許可する",
        "tests/architecture/core/dependencies.py",
        "target in ALLOWED[owner]",
        "owner in ALLOWED",
        "tests/architecture/core/test_rule_checks.py::test_boundary_checker_rejects_cross_layer_imports",
    ),
    Mutation(
        "architecture",
        "相対インポートの検査を飛ばす",
        "tests/architecture/core/dependencies.py",
        "elif isinstance(node, ast.ImportFrom):",
        "elif isinstance(node, ast.ImportFrom) and not node.level:",
        "tests/architecture/core/test_rule_checks.py::test_relative_imports_resolve_with_original_line_numbers",
    ),
    Mutation(
        "architecture",
        "共有ガイドの利用も拒否する",
        "tests/architecture/core/dependencies.py",
        'module == "app.core.chat_search" and',
        'module == "agent.unused" and',
        "tests/architecture/core/test_rule_checks.py::test_boundary_checker_accepts_supported_collaboration",
    ),
    Mutation(
        "architecture",
        "新規パッケージを無条件にバックエンドとして扱う",
        "tests/architecture/core/dependencies.py",
        'raise ValueError(f"{path}: 新しいパッケージの依存規則を定義してください")',
        'return "app"',
        "tests/architecture/core/test_rule_checks.py::test_new_package_requires_layer_rules",
    ),
    Mutation(
        "architecture",
        "コード例の見出しを文書の表題として採用する",
        "tests/architecture/core/test_documents.py",
        'if not fence and line.startswith("# "):',
        'if line.startswith("# "):',
        "tests/architecture/core/test_rule_checks.py::test_document_checker_uses_title_outside_code_examples",
    ),
    Mutation(
        "architecture",
        "生成設計書を検査対象から外す",
        "tests/architecture/core/project.py",
        "if name not in EXCLUDED",
        'if name != "generated" and name not in EXCLUDED',
        "tests/architecture/core/test_rule_checks.py::test_project_discovery_includes_new_components",
    ),
    Mutation(
        "architecture",
        "長さだけで重みのハッシュを受け付ける",
        "tests/architecture/model/model_artifacts.py",
        ' or any(ch not in "0123456789abcdef" for ch in digest)',
        "",
        "tests/architecture/core/test_rule_checks.py::test_model_checker_rejects_unpinned_weight",
    ),
    Mutation(
        "architecture",
        "非同期テストを日本語説明の検査対象から外す",
        "tests/architecture/core/test_case_descriptions.py",
        "(ast.FunctionDef, ast.AsyncFunctionDef)",
        "ast.FunctionDef",
        "tests/architecture/core/test_rule_checks.py::test_case_discovery_includes_async_class_methods",
    ),
    Mutation(
        "architecture",
        "設計解析に正規表現を許可する",
        "tests/architecture/tools/test_design_sources.py",
        'if imported.split(".")[0] in REGEX:',
        "if False:",
        "tests/architecture/tools/test_design_sources.py::test_analysis_policy_follows_renamed_helpers_and_relative_imports",
    ),
    Mutation(
        "lambda-layer",
        "Layerに依存を配置するディレクトリを誤る",
        "packages/tools/packaging/build_backend.py",
        'ZipInfo("python/" + name, date_time=',
        'ZipInfo("wrong/" + name, date_time=',
        "packages/tools/tests/test_lambda_layer.py::test_layer_rebuild_is_reproducible",
    ),
    Mutation(
        "coverage",
        "エージェントとモデルの未実行ファイルを分母から除外する",
        "pyproject.toml",
        '    "packages/agent/src",\n',
        "",
        "packages/tools/tests/test_ci_scope.py::test_coverage_includes_all_runtime_layers_and_unexecuted_files",
    ),
    Mutation(
        "model",
        "取得したモデルのチェックサムを検証しない",
        "packages/model/src/model_runtime.py",
        'if "sha256" in item:',
        "if False:",
        "packages/model/tests/test_model_workers.py::test_model_download_verifies_digest_before_reuse",
    ),
    Mutation(
        "backend",
        "チャットの参照ロールに商品の更新権限を加える",
        "packages/backend/src/app/migrate.py",
        "GRANT SELECT ON assets, asset_routes TO tsugite_chat",
        "GRANT SELECT, UPDATE ON assets, asset_routes TO tsugite_chat",
        "packages/backend/tests/test_migrate.py::test_grants_public_tables_without_altering_the_schema[chat]",
    ),
    Mutation(
        "frontend",
        "未取得のメトリクスを描画時に直接参照する",
        "packages/frontend/src/web_app/components/dashboard.py",
        'data = ctx.get("home_metrics")',
        'data = ctx["home_metrics"]',
        "packages/frontend/tests/test_dashboard.py::test_dashboard_recovers_from_metrics_failure",
    ),
    Mutation(
        "backend",
        "時間帯の呼び出し件数を旧ページサイズの500件で打ち切る",
        "packages/backend/src/app/apis/governance/observability.py",
        'func.count().label("calls")',
        'case((func.count() > 500, 500), else_=func.count()).label("calls")',
        "packages/backend/tests/test_governance.py::test_admin_metrics_across_pages",
    ),
    Mutation(
        "frontend",
        "認証アプリの検証後に古いセッションを再利用する",
        "packages/frontend/src/web_app/apis/portal_auth.py",
        'self.session = verified["Session"]',
        "self.session = self.session",
        "packages/frontend/tests/test_portal_login.py::test_invitation_and_totp_setup",
    ),
    Mutation(
        "ci",
        "ファイル移動時に移動元の変更を見落とす",
        "packages/tools/ci/ci_scope.py",
        '"--no-renames"',
        '"--find-renames"',
        "packages/tools/tests/test_ci_scope.py::test_git_diff_includes_deleted_and_both_renamed_paths",
    ),
    Mutation(
        "ci",
        "以前の実行行を含むテスト層の再計測を省く",
        "packages/tools/ci/ci_scope.py",
        "measured_changes\n                and part.is_file()",
        "False",
        "packages/tools/tests/test_ci_scope.py::test_measured_source_invalidates_suites_that_executed_it",
    ),
    Mutation(
        "tools",
        "既存要件の編集だけでfeatブランチを許可する",
        "packages/tools/design/requirements.py",
        '"--diff-filter=A"',
        '"--diff-filter=AM"',
        "packages/tools/tests/test_requirements.py::test_feature_requires_added_requirement",
    ),
    Mutation(
        "tools",
        "未定義の用語を要件の見出しで許可する",
        "packages/tools/design/requirements.py",
        "if unknown:",
        "if False:",
        "packages/tools/tests/test_requirements.py::test_undefined_term_in_condition_or_result_fails",
    ),
    Mutation(
        "agent",
        "生成クエリだけに一致する商品も候補に含める",
        "packages/agent/src/chat_retrieval.py",
        " and (index == 0 or similarities[0] >= 0.39)",
        "",
        "packages/agent/tests/test_agent_retrieval.py::test_rewritten_similarity_needs_support_from_original_question",
    ),
    Mutation(
        "frontend",
        "候補の商品リンクがカタログのトップを指す",
        "packages/frontend/src/web_app/components/chat_views.py",
        'href="#/api/" + quote(product["id"], safe="")',
        'href="#/catalog"',
        "packages/frontend/tests/test_components.py::test_chat_product_and_guide_are_linked",
    ),
    Mutation(
        "infra",
        "モデルの予備領域を増やす",
        "packages/infra/src/components/chat.py",
        "ephemeral_storage_size=Size.mebibytes(512)",
        "ephemeral_storage_size=Size.mebibytes(1024)",
        "packages/infra/tests/test_cost.py::test_chat_uses_separate_on_demand_python_functions",
    ),
    Mutation(
        "backend",
        "設計項目の直前の和名コメントを読み飛ばす",
        "packages/database/src/tsugite_db/source_docs.py",
        "self.comments.get(node.lineno - 1",
        "self.comments.get(node.lineno - 2",
        "tests/architecture/tools/test_design_sources.py::"
        "test_schema_field_uses_only_the_comment_on_its_declaration",
    ),
    Mutation(
        "backend",
        "設計解析に別名で正規表現を取り込む",
        "packages/backend/src/app/design_names.py",
        "import inspect",
        "import inspect\nimport re as parser",
        "tests/architecture/tools/test_design_sources.py::"
        "test_design_analysis_uses_only_python_sources_and_syntax_trees",
    ),
    Mutation(
        "backend",
        "JSON Pointerのスラッシュ展開を壊す",
        "packages/backend/src/app/core/openapi.py",
        'part.replace("~1", "/")',
        'part.replace("~1", "-")',
        "packages/backend/tests/test_openapi.py::test_resolves_path_item_references_in_order",
    ),
    Mutation(
        "backend",
        "OpenAPIの拡張項目を通常パスとして扱う",
        "packages/backend/src/app/core/openapi.py",
        'if not path.startswith("/"):',
        'if path.startswith("x-disabled"):',
        "packages/backend/tests/test_openapi.py::test_skips_invalid_path_item_without_losing_valid_paths",
    ),
    Mutation(
        "backend",
        "Aurora DSQLの接続をシステムCA参照に戻す",
        "packages/database/src/tsugite_db/session.py",
        "sslrootcert=certifi.where(),",
        'sslrootcert="system",',
        "packages/database/tests/test_session.py::test_dsql_uses_a_bundled_ca_for_full_tls_verification",
    ),
    Mutation(
        "backend",
        "Aurora DSQLの接続でホスト名を検証しない",
        "packages/database/src/tsugite_db/session.py",
        'sslmode="verify-full",',
        'sslmode="require",',
        "packages/database/tests/test_session.py::test_dsql_uses_a_bundled_ca_for_full_tls_verification",
    ),
    Mutation(
        "backend",
        "Aurora DSQLのマイグレーションで方言のカラム取得に戻す",
        "packages/database/src/tsugite_db/migration_columns.py",
        'connection.dialect.name != "auroradsql"',
        'connection.dialect.name == "auroradsql"',
        "packages/database/tests/test_migration_columns.py::"
        "test_dsql_column_names_use_the_system_catalog",
    ),
    Mutation(
        "backend",
        "Aurora DSQLに public スキーマへの直接付与を発行する",
        "packages/backend/src/app/migrate.py",
        "        # DSQL protects the public schema, and its USAGE is inherited through PUBLIC.",
        '        conn.exec_driver_sql("GRANT USAGE ON SCHEMA public TO tsugite_app")',
        "packages/backend/tests/test_migrate.py::test_grants_public_tables_without_altering_the_schema",
    ),
    Mutation(
        "frontend",
        "操作側のパラメーターをパス側の定義で上書きする",
        "packages/frontend/src/web_app/content/openapi_fields.py",
        "for source in (item, operation):",
        "for source in (operation, item):",
        "packages/frontend/tests/test_openapi_fields.py::"
        "test_operation_overrides_path_parameter_and_resolves_pointer",
    ),
    Mutation(
        "frontend",
        "一覧の開閉ボタンを標準の三角付き見出しに戻す",
        "packages/frontend/src/web_app/components/list_layout.py",
        'with t.details(classes="list-disclosure", open=expanded):',
        "with t.details(open=expanded):",
        "packages/frontend/tests/test_components.py::test_log_search_starts_collapsed_and_shows_active_conditions",
    ),
    Mutation(
        "frontend",
        "日時指定で終了日時を開始日時と同じにする",
        "packages/frontend/src/web_app/components/activity_filters.py",
        'return timestamp("start"), timestamp("end")',
        'return timestamp("start"), timestamp("start")',
        "packages/frontend/tests/test_required_monitoring.py::test_apply_monitoring_filters",
    ),
    Mutation(
        "frontend",
        "一覧の検索条件を常に展開する",
        "packages/frontend/src/web_app/components/list_layout.py",
        'with t.details(classes="list-disclosure", open=expanded):',
        'with t.details(classes="list-disclosure", open=True):',
        "packages/frontend/tests/test_components.py::test_log_search_starts_collapsed_and_shows_active_conditions",
    ),
    Mutation(
        "frontend",
        "ガイドの条件をクリアした後にフォーカスを戻さない",
        "packages/frontend/src/web_app/components/guide_views.py",
        '        document.getElementById("guide-query").focus()\n',
        "",
        "packages/frontend/tests/test_components.py::test_guide_reset_restores_role_and_keyboard_focus",
    ),
    Mutation(
        "infra",
        "Lambdaの割当メモリーを増やす",
        "packages/infra/src/components/functions.py",
        "memory_size=768,",
        "memory_size=1024,",
        "packages/infra/tests/test_cost.py::test_cost_drivers_are_bounded",
    ),
    Mutation(
        "infra",
        "リソース名を自動生成ID付きの名前に戻す",
        "packages/infra/src/components/ownership.py",
        '"Name": name',
        '"Name": stack.get_logical_id(resource)',
        "packages/infra/tests/test_stack.py::test_every_resource_has_ownership",
    ),
    Mutation(
        "infra",
        "リソースの管理者タグの値を誤る",
        "packages/infra/src/components/ownership.py",
        '"ManagedBy": "AWS-CDK"',
        '"ManagedBy": "Other"',
        "packages/infra/tests/test_stack.py::test_every_resource_has_ownership",
    ),
    Mutation(
        "infra",
        "ポータルURLのスタック出力名を変更する",
        "packages/infra/src/stack.py",
        'CfnOutput(self, "PortalUrl",',
        'CfnOutput(self, "ChangedPortalUrl",',
        "packages/infra/tests/test_cdk_regression.py::test_cloudformation_structure_matches_snapshot",
    ),
    Mutation(
        "bootstrap",
        "招待したユーザーと異なる識別子でも管理者にする",
        "packages/tools/operations/bootstrap_admin.py",
        'if not any(attr == {"Name": "sub", "Value": subject} for attr in user["UserAttributes"]):',
        "if False:",
        "packages/tools/tests/test_bootstrap_admin.py::test_replaced_user_cannot_be_promoted",
    ),
    Mutation(
        "portal-usability",
        "理由の入力後に利用権取消の確認を省く",
        "packages/frontend/src/web_app/actions/requests.py",
        "if verb and not window.confirm(",
        "if False and not window.confirm(",
        "packages/frontend/tests/test_required_product_actions.py::test_review_requires_reason_and_confirmation",
    ),
    Mutation(
        "git-hooks",
        "フック検証用リポジトリに元の浅い履歴を引き継ぐ",
        "packages/tools/testing/create_git_hook_fixture.sh",
        'mkdir -- "$work"',
        'git clone --quiet --local "$source" "$work"\nexit 0',
        "packages/tools/tests/test_git_hook_fixture.py::test_independent_history[shallow]",
    ),
    Mutation(
        "decision-types",
        "診断が出た行を照合しない",
        "packages/tools/testing/compare_decision_types.py",
        "line in lines",
        "True",
        "packages/tools/tests/test_compare_decision_types.py::test_relevant_diagnostic_requires_rule_and_line",
    ),
)


def copy_sources(workspace):
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).split(b"\0")
    for name in filter(None, paths):
        path = Path(os.fsdecode(name))
        target = workspace / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, target)


def run_test(workspace, target):
    report = workspace / "mutation-test.xml"
    report.unlink(missing_ok=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", f"--junitxml={report}", target],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    cases = list(ElementTree.parse(report).iter("testcase")) if report.exists() else []
    return result, cases


def detected(returncode: int, cases: list[ElementTree.Element]) -> bool:
    return (
        returncode == 1
        and any(case.find("failure") is not None for case in cases)
        and not any(case.find("error") is not None for case in cases)
    )


def catalog_snapshot(source: str) -> tuple[str, dict[str, set[str]]]:
    """実行器の構文と、層ごとの静的な変異定義を分ける。"""
    tree = ast.parse(source)
    layers: dict[str, set[str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or ast.unparse(node.targets[0]) != "MUTATIONS":
            continue
        if not isinstance(node.value, ast.Tuple):
            break
        for entry in node.value.elts:
            if (
                not isinstance(entry, ast.Call)
                or ast.unparse(entry.func) != "Mutation"
                or entry.keywords
            ):
                raise ValueError("静的な変異定義ではありません")
            values = [ast.literal_eval(arg) for arg in entry.args]
            if len(values) != 6 or not all(isinstance(value, str) for value in values):
                raise ValueError("変異定義の引数が不正です")
            layers.setdefault(values[0], set()).add(ast.dump(entry))
        node.value.elts.clear()
        return ast.dump(tree), layers
    raise ValueError("変異定義がありません")


def catalog_changes(previous: str, current: str) -> set[str] | None:
    """実行器が同じなら、追加・削除・更新された定義が属する層を返す。"""
    try:
        old_runner, old = catalog_snapshot(previous)
        new_runner, new = catalog_snapshot(current)
    except (SyntaxError, ValueError) as error:
        print(f"変異定義を比較できないため全層を検証します: {error}", file=sys.stderr)
        return None
    if old_runner != new_runner:
        return None
    return {layer for layer in new if old.get(layer) != new[layer]}


def changed_layers(paths: set[str], catalog: set[str] | None = None) -> set[str]:
    """変更した配布単位・開発ツールの分野に登録した変異を選ぶ。"""

    def area(path: str) -> tuple[str, ...]:
        parts = Path(path).parts
        if parts[:2] == ("packages", "tools") or parts[:1] == ("tests",):
            return parts[:3]
        return parts[:2] if parts[:1] == ("packages",) else parts

    runner = "packages/tools/testing/mutation_test.py"
    shared = {
        ".github/workflows/mutation.yml",
        "Taskfile.yml",
        "pyproject.toml",
        "uv.lock",
        ".python-version",
        "conftest.py",
    }
    if paths & shared or (runner in paths and catalog is None):
        return {entry.layer for entry in MUTATIONS}
    changed = {area(path) for path in paths - {runner}}
    return (catalog or set()) | {
        entry.layer
        for entry in MUTATIONS
        if area(entry.source) in changed or entry.test.partition("::")[0] in paths
    }


def parallel_groups(layers: set[str]) -> list[list[str]]:
    """ケース数の多い層から、割り当て済みのケース数が最少の組へ配る。"""
    counts = Counter(entry.layer for entry in MUTATIONS)
    groups: list[list[str]] = [[] for _ in range(min(8, len(layers)))]
    for layer in sorted(layers, key=lambda name: (-counts[name], name)):
        group = min(groups, key=lambda names: sum(counts[name] for name in names))
        group.append(layer)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layer", choices=sorted({entry.layer for entry in MUTATIONS}), action="append")
    parser.add_argument("--list-layers", metavar="BASE")
    args = parser.parse_args()
    if args.list_layers is not None:
        layers = {entry.layer for entry in MUTATIONS}
        if args.list_layers:
            base = subprocess.check_output(
                ["git", "merge-base", args.list_layers, "HEAD"], text=True
            ).strip()
            files = subprocess.check_output(
                ["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD"]
            )
            changed = {os.fsdecode(path) for path in files.split(b"\0") if path}
            runner = Path(__file__).relative_to(ROOT).as_posix()
            catalog = None
            if runner in changed:
                old = subprocess.run(["git", "show", f"{base}:{runner}"], capture_output=True)
                if old.returncode == 0:
                    catalog = catalog_changes(
                        old.stdout.decode(), Path(__file__).read_text(encoding="utf-8")
                    )
            layers = changed_layers(changed, catalog)
        browser_layers = {m.layer for m in MUTATIONS if m.test.startswith("tests/e2e/browser/")}
        groups = [
            {"layers": group, "browser": bool(browser_layers.intersection(group))}
            for group in parallel_groups(layers)
        ]
        print("groups=" + json.dumps(groups))
        return 0
    selected = [entry for entry in MUTATIONS if not args.layer or entry.layer in args.layer]
    failed = []
    with TemporaryDirectory(prefix="tsugite-mutation-") as directory:
        workspace = Path(directory)
        copy_sources(workspace)
        for mutation in selected:
            baseline, cases = run_test(workspace, mutation.test)
            if (
                baseline.returncode
                or not cases
                or any(case.find("skipped") is not None for case in cases)
            ):
                print(baseline.stdout + baseline.stderr, file=sys.stderr)
                failed.append(f"{mutation.name}（基準テストが成功しなかった）")
                continue
            path = workspace / mutation.source
            source = path.read_text(encoding="utf-8")
            if source.count(mutation.before) != 1:
                failed.append(f"{mutation.name}（変更対象を特定できなかった）")
                continue
            path.write_text(source.replace(mutation.before, mutation.after, 1), encoding="utf-8")
            try:
                result, cases = run_test(workspace, mutation.test)
            finally:
                path.write_text(source, encoding="utf-8")
            if detected(result.returncode, cases):
                print(f"検出: {mutation.layer} / {mutation.name}", flush=True)
            else:
                print(result.stdout + result.stderr, file=sys.stderr)
                failed.append(f"{mutation.name}（対象テストの失敗で検出できなかった）")
    print(f"{len(selected) - len(failed)}/{len(selected)} 件の変更を検出")
    for failure in failed:
        print(failure, file=sys.stderr)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
