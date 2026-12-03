"""全実装のインポートを調べ、配布単位を越える未許可の依存を検出する。"""

from .dependencies import ALLOWED, dependency_violations, layer, source_module
from .project import ROOT, project_files


def test_runtime_dependencies_respect_layer_boundaries():
    """全実装のインポートを調べ、配布単位を越える未許可の依存を検出する。"""
    covered, errors = set(), []
    for path in project_files(ROOT, ".py"):
        relative = path.relative_to(ROOT)
        if "tests" in relative.parts or path.name == "conftest.py":
            continue
        covered.add(layer(source_module(relative)))
        errors.extend(dependency_violations(relative, path.read_bytes()))
    assert covered == set(ALLOWED), f"検査できていない層: {set(ALLOWED) - covered}"
    assert not errors, "\n".join(errors)


def test_io_adapters_stay_in_their_layer():
    """エージェント・推論・画面・入力スキーマから責務外の通信や永続化に依存すると検出する。"""
    from pathlib import Path

    rejected = {
        "agent/src/chat_retrieval.py": "from urllib import request as transport",
        "model/src/decision.py": "from boto3 import client as connect",
        "frontend/src/web_app/pages/chat/view.py": "from pyodide.http import pyfetch as fetch",
        "backend/src/app/schemas/example.py": "from sqlalchemy.orm import Session",
        "backend/src/app/outputs/example.py": "from app.integrations import upstream",
    }
    for path, statement in rejected.items():
        errors = dependency_violations(Path("packages", path), statement)
        assert len(errors) == 1 and "責務外" in errors[0], path
    for path, statement in {
        "model/src/model_runtime.py": "import boto3",
        "frontend/src/web_app/apis/client.py": "from pyodide.http import pyfetch",
        "agent/src/chat_retrieval.py": "from urllib.parse import urlencode",
    }.items():
        assert not dependency_violations(Path("packages", path), statement), path
