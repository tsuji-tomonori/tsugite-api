"""配備用コードとLayerだけでモデルを読み込み、外部パッケージの読み込み元を確認する。"""

import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest

BUILD = Path(__file__).resolve().parents[3] / "build"


@pytest.mark.parametrize(
    "code,layer,handler,version",
    [
        pytest.param(
            "chat-decision",
            "decision-model",
            "decision",
            "3.14",
            marks=pytest.mark.case_detail("判定用の依存からネイティブ推論ライブラリを読み込む"),
        ),
        pytest.param(
            "chat-llm",
            "model-sdk",
            "completion",
            "3.15",
            marks=pytest.mark.case_detail("生成用の依存からモデル取得用SDKを読み込む"),
        ),
    ],
)
def test_model_imports_from_deployment_packages(tmp_path, code, layer, handler, version):
    """配備用コードとLayerだけでモデルを読み込み、外部パッケージの読み込み元を確認する。"""
    code_dir = BUILD / code
    layer_dir = tmp_path / "opt"
    with ZipFile(BUILD / f"{layer}-layer.zip") as archive:
        archive.extractall(layer_dir)
    with ZipFile(BUILD / "logging-layer.zip") as logging:
        logging.extractall(layer_dir)
    if handler == "decision":
        with ZipFile(BUILD / "decision-weights-layer.zip") as weights:
            weights.extractall(layer_dir)
    script = """
import importlib
import importlib.util
import sys
from pathlib import Path
code, dependencies, handler = sys.argv[1:]
sys.path[:0] = [code, dependencies]
module = importlib.import_module(handler)
assert Path(module.__file__).parent == Path(code)
names = ["boto3", "tsugite_logging"]
if handler == "decision":
    names.extend(["numpy", "onnxruntime", "tokenizers"])
    assert module.MODEL_DIR == Path("/opt/models/decision")
    module.MODEL_DIR = Path(dependencies).parent / module.MODEL_DIR.relative_to("/opt")
    vectors = module.handler({"texts": ["商品の検索"]}, None)["vectors"]
    assert len(vectors) == 1 and len(vectors[0]) > 0 and any(vectors[0])
    assert "CPUExecutionProvider" in importlib.import_module("onnxruntime").get_available_providers()
else:
    assert not any(importlib.util.find_spec(name) for name in ("onnxruntime", "numpy", "tokenizers"))
for name in names:
    assert Path(importlib.import_module(name).__file__).is_relative_to(dependencies), name
"""
    result = subprocess.run(
        [
            "uv",
            "run",
            "--no-project",
            "--python",
            version,
            "python",
            "-I",
            "-S",
            "-c",
            script,
            str(code_dir),
            str(layer_dir / "python"),
            handler,
        ],
        cwd=tmp_path,
    )
    assert result.returncode == 0


def test_agent_imports_from_worker_deployment_package(tmp_path):
    """配備用コードとLayerだけでワーカーを読み込み、同梱ガイドを使って回答を生成できる。"""
    code = BUILD / "lambda"
    with ZipFile(BUILD / "runtime-layer.zip") as archive:
        archive.extractall(tmp_path)
    with ZipFile(BUILD / "logging-layer.zip") as logging:
        logging.extractall(tmp_path)
    script = """
import sys
from pathlib import Path
code, dependencies = sys.argv[1:]
sys.path[:0] = [code, dependencies]
from app.core import chat_jobs as jobs
from app.core.auth import Actor
assert Path(jobs.__file__).resolve().is_relative_to(code)
assert callable(jobs.handler)
assert not any(Path(code, name).exists() for name in ("decision.py", "completion.py", "model_runtime.py", "manifest.json"))
viewer = Actor("consumer", frozenset(), frozenset(), False, False)
result = jobs.ask("APIキーを発行する手順を教えて", lambda: [], viewer, lambda *_: {})
assert result["kind"] == "manual" and result["keys"]
"""
    result = subprocess.run(
        [
            "uv",
            "run",
            "--no-project",
            "--python",
            "3.15",
            "python",
            "-I",
            "-S",
            "-c",
            script,
            str(code),
            str(tmp_path / "python"),
        ],
        cwd=tmp_path,
        timeout=120,
    )
    assert result.returncode == 0
