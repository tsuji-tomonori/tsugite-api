"""推論の予算・実行経路・モデル識別と計測の開発要件を検査する。"""

import ast
import json
from graphlib import TopologicalSorter
from types import SimpleNamespace
from typing import get_type_hints
from unittest.mock import Mock

import pytest

from packages.model.tests.test_model_workers import load_worker

from ..core.project import ROOT
from ..core.rule_sources import calls, modules, require_clean


def test_model_gateway():
    """モデルパッケージ以外の配布コードから推論SDKを直接インポートしない。"""
    bad = []
    for p, t in modules().items():
        if p.parts[1] == "model":
            continue
        for n in ast.walk(t):
            if isinstance(n, (ast.Import, ast.ImportFrom)) and any(
                a.split(".")[0] in {"openai", "anthropic", "onnxruntime", "llama_cpp", "transformers"}
                for a in [getattr(n, "module", "") or "", *(alias.name for alias in n.names)]
            ):
                bad.append((p, n.lineno))
            if isinstance(n, ast.Call) and any(
                getattr(a, "value", None) == "bedrock-runtime" for a in n.args
            ):
                bad.append((p, n.lineno))
    require_clean(bad, "モデルのゲートウェイ経由で推論してください")


def test_agent_call_graph():
    """検索エージェントの関数呼び出しグラフに再帰を許さない。"""
    for t in modules("packages/agent/src").values():
        functions = {n.name: n for n in t.body if isinstance(n, ast.FunctionDef)}
        graph = {
            name: {callee for callee, _ in calls(f) if callee in functions}
            for name, f in functions.items()
        }
        tuple(TopologicalSorter(graph).static_order())


def test_model_registry():
    """配布コードではmanifestのモデルリポジトリ名を直接指定しない。"""
    manifest = json.loads((ROOT / "packages/model/src/manifest.json").read_text())
    repos = {item["repo"] for items in manifest.values() for item in items}
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in ast.walk(t)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in repos
        ),
        "モデル名をmanifestから取得してください",
    )


@pytest.fixture
def measured_calls(monkeypatch, capsys):
    runtime = load_worker("model_runtime", monkeypatch)
    clock = iter([0, 250_000_000, 1_000_000_000, 1_250_000_000])
    monkeypatch.setattr(runtime, "perf_counter_ns", lambda: next(clock))
    ctx = SimpleNamespace(memory_limit_in_mb="2048")
    assert runtime.logged_model(lambda event, context: 7)({}, ctx) == 7
    with pytest.raises(ValueError, match="計測"):
        runtime.logged_model(Mock(side_effect=ValueError("計測")))({}, ctx)
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def test_model_latency(measured_calls):
    """モデル呼び出しの処理時間を成否にかかわらずミリ秒で記録する。"""
    assert [r.get("model_duration_ms") for r in measured_calls] == [250, 250], "[model-duration-ms]"


def test_model_compute(measured_calls):
    """モデル呼び出しの計算使用量を成否にかかわらずGB秒で記録する。"""
    assert [r.get("model_compute_gb_seconds") for r in measured_calls] == [0.5, 0.5], "[model-gb-s]"


def test_prompt_version(monkeypatch):
    """各生成ワーカーで実際に使ったシステム指示の版を識別する。"""
    from hashlib import sha256

    worker = load_worker("completion", monkeypatch, model_runtime=Mock())
    captured = Mock(return_value={})
    monkeypatch.setattr(worker, "complete", captured)
    for role, event in (
        ("tool", {"question": "在庫", "allowed": ["catalog"]}),
        ("generate", {"question": "在庫", "evidence": [], "headings": ["手順"]}),
    ):
        monkeypatch.setenv("MODEL_ROLE", role)
        worker.handler(event, None)
        _, system, _, _, _ = captured.call_args.args
        assert event.get("prompt_id") == f"{role}-{sha256(system.encode()).hexdigest()[:16]}", "[prompt]"


def test_chat_identifier_boundary():
    """チャット受付・応答・照会・保存キーで同じ専用のジョブ識別子型を使用する。"""
    from uuid import UUID

    from app.apis.discover.chat import chat_result
    from app.core.chat_jobs import key_for
    from app.schemas.chat import ChatJobId, ChatQuestion, ChatReceipt

    assert ChatJobId.__supertype__ is UUID
    for f in (ChatQuestion, ChatReceipt, chat_result, key_for):
        assert get_type_hints(f)["job_id"] is ChatJobId


@pytest.mark.parametrize(
    ("budget", "expected", "observation"),
    (
        pytest.param(
            0,
            [],
            "generation-budget-zero",
            id="zero",
            marks=pytest.mark.case_detail("予算が0なら検索計画と回答生成のどちらにもリクエストしない。"),
        ),
        pytest.param(
            3,
            [("tool", 3)],
            "generation-budget-exhausted",
            id="exhausted",
            marks=pytest.mark.case_detail("検索計画だけで予算を使い切ったら回答生成を呼ばない。"),
        ),
        pytest.param(
            80,
            [("tool", 76), ("generate", 4)],
            "generation-budget-residual",
            id="residual",
            marks=pytest.mark.case_detail(
                "計画に76トークンを割り当てたら、回答には残り4だけ割り当てる。"
            ),
        ),
        pytest.param(
            200,
            [("tool", 76), ("generate", 64)],
            "generation-budget-role-limit",
            id="role-limit",
            marks=pytest.mark.case_detail("十分な予算があっても各モデルには役割ごとの上限を渡す。"),
        ),
    ),
)
def test_agent_generation_budget(monkeypatch, budget, expected, observation):
    """検索計画と回答生成の合計が質問ごとの予算以内に収まり、予算ゼロなら生成を呼ばない。"""
    from chat_retrieval import Candidates, decide

    worker = load_worker("completion", monkeypatch, model_runtime=Mock())
    requests, limits = [], []

    def model(role, payload):
        if role == "decision":
            return {}
        requests.append((role, payload.get("max_tokens")))
        monkeypatch.setenv("MODEL_ROLE", role)

        def complete(role, system, data, schema, tokens):
            limits.append((role, tokens))
            return {"action": "manual", "query": "手順"} if role == "tool" else {"source": 0, "step": 0}

        monkeypatch.setattr(worker, "complete", complete)
        return worker.handler(payload, None)

    def search(kind, query):
        return Candidates("手順", ["guide"], [], [], {"guide"}, {"guide": ("手順", ["登録"])})

    result = decide("登録の手順", search, model, token_budget=budget)
    assert (requests, limits) == (expected, expected), f"[{observation}] {requests=} {limits=}"
    assert result == {"kind": "manual", "keys": ["guide"], "focus": ["guide", 0]}
