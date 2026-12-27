#!/usr/bin/env bash
# 有限モデルの不変条件、全名前付き操作列と本番コードの観測結果を検証する。
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
quint="$root/tests/formal/node_modules/.bin/quint"
out="$root/artifacts/formal"
mkdir -p "$out"
for model in "$root"/tests/formal/*.qnt "$root"/tests/formal/compositions/*.qnt "$root"/tests/formal/recovery/*.qnt; do
    "$quint" typecheck "$model"
done
python3 tests/formal/document.py --quint "$quint" --check
python3 tests/formal/input_labels.py --quint "$quint"
uv run --locked --package tsugite-frontend --group dev python -m pytest -q tests/architecture/frontend/test_input_labels.py packages/frontend/tests/test_input_labels.py --junitxml="$out/input-labels.xml"
uv run --locked --package tsugite-frontend --group dev python -m pytest -q packages/frontend/tests/test_quint_screen_access.py --junitxml="$out/screen-access.xml"
python3 tests/formal/input_labels.py --report "$out/input-labels.xml"
python3 -m tests.formal.generate --quint "$quint"
for spec in "$root"/tests/formal/*.qnt "$root"/tests/formal/compositions/*.qnt "$root"/tests/formal/recovery/*.qnt; do
    relative=${spec#"$root/tests/formal/"}
    model=${relative%.qnt}
    key=${model//\//-}
    mkdir -p "$out/work/$key"
    (cd "$out/work/$key" && "$quint" verify "$spec" --backend=tlc --invariant=safe) > "$out/$key.log" 2>&1 || {
        cat "$out/$key.log"
        exit 1
    }
done
"$quint" test "$root/tests/formal/compositions/listing.qnt" --backend=typescript --seed=1
"$quint" test "$root/tests/formal/compositions/authority.qnt" --backend=typescript --seed=1
QUINT_SAMPLE_EXECUTABLE="$quint" FORMAL_COVERAGE_REPORT="$out/coverage.md" FORMAL_CLASSIFICATION_REPORT="$out/classification.md" FORMAL_QUALITY_REPORT="$out/requirement-quality.md" BUSINESS_TRACEABILITY_REPORT="$out/business-traceability.md" CROSS_LAYER_REPORT="$out/cross-layer-refinement.md" uv run --locked --package tsugite-backend --group dev python -m pytest -q -o "junit_suite_name=formal-$(git rev-parse HEAD)" -o xfail_strict=true tests/formal/test_sample.py tests/formal/test_policy_parser.py tests/architecture/core/test_formal_contracts.py packages/tools/tests/test_business_traceability.py packages/tools/tests/test_cross_layer_refinement.py packages/tools/tests/test_formal_case_generation.py packages/tools/tests/test_requirement_formalization.py packages/backend/tests/test_quint*.py packages/backend/tests/test_decision_replay.py tests/architecture/core/test_decision_witness.py --junitxml="$out/replay.xml"
python3 -m packages.tools.testing.formal_verification --report "$out/replay.xml" --proof-dir "$out" --output "$out/verification.md"
python3 -m tests.formal.sample_report --report "$out/replay.xml"
uv run --locked --all-packages python -m tests.support.obligation_trace "$out/cross-layer-refinement.md"
uv run --locked --all-packages python -m tests.support.decision_witness "$out/replay.xml" "$out/trace.json"
uv run --locked --all-packages python -m tests.support.obligation_scope "$out/scope.json"
