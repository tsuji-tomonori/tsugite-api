"""サービス連携と推論の変異ケースを定義する。"""

from ._case import Mutation

MUTATIONS = (
    Mutation(
        "api-auth",
        "監査保存時の例外を最初の拒否理由に置き換える",
        "packages/api-auth/src/api_auth/authorizer.py",
        "reason=type(exc).__name__, exception=exc",
        "reason=type(exc).__name__",
        "packages/api-auth/tests/test_diagnostics.py::test_denial_audit_failure_reports_storage_error",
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
        "origin-boundary",
        "商品APIが入口の検証を省く",
        "packages/api-auth/src/api_auth/authorizer.py",
        'if not secrets.compare_digest(headers.get("x-tsugite-origin", ""), os.environ["ORIGIN_SECRET"]):',
        "if False:",
        "packages/backend/tests/test_gateway_event.py::test_gateway_authorizer_rechecks_each_invocation",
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
        "model-layer",
        "判定モデルを専用Layerと異なるパスから読む",
        "packages/model/src/decision.py",
        'Path("/opt/models/decision")',
        'Path("/tmp/models/decision")',
        "packages/model/tests/test_model_workers.py::test_embedding_load_reuses_cpu_model_and_tokenizer",
    ),
    Mutation(
        "model",
        "埋め込みの最大絶対差を互換性の判定から外す",
        "packages/model/tests/numpy_compatibility.py",
        "max_abs <= TOLERANCE and min_cos",
        "min_cos",
        "packages/model/tests/test_numpy_compatibility.py::test_numpy_comparison_detects_regression",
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
        "agent",
        "生成クエリだけに一致する商品も候補に含める",
        "packages/agent/src/chat_retrieval.py",
        " and (index == 0 or similarities[0] >= 0.39)",
        "",
        "packages/agent/tests/test_agent_retrieval.py::test_rewritten_similarity_needs_support_from_original_question",
    ),
)
